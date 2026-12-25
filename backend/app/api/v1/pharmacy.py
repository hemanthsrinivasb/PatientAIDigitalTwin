"""Ordering prescribed medicines from the platform's pharmacy desk."""
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import func, select

from app.api.common import Input, Page, Phone, Text, found, page_params, paged, utc
from app.core.deps import CurrentUser, Db, audit, require
from app.models.web import MedicineOrder, MedicineOrderEvent, MedicineOrderItem
from app.services import notify
from models.clinical_entities import Prescription, PrescriptionMedication
from models.doctor import Doctor
from models.patient import Patient
from models.user import User

router = APIRouter(tags=["Medicine orders"])

VALID_DAYS = 365  # older prescriptions need a new one from the doctor
DEFAULT_DAYS = 30  # when the doctor wrote no duration
CLOSED = ("DECLINED", "CANCELLED")
NEXT = {"PLACED": ("ACCEPTED", "DECLINED"), "ACCEPTED": ("PACKED", "DECLINED"),
        "PACKED": ("OUT_FOR_DELIVERY",), "OUT_FOR_DELIVERY": ("DELIVERED",)}
NEWS = {"ACCEPTED": "The pharmacy accepted your order.", "PACKED": "Your order is packed.",
        "OUT_FOR_DELIVERY": "Your order is on its way.", "DELIVERED": "Your order was delivered.",
        "DECLINED": "The pharmacy could not accept your order. The reason is with the order."}


class OrderItem(Input):
    medication_id: int
    days: Annotated[int, Field(ge=1, le=365)]


class OrderInput(Input):
    items: Annotated[list[OrderItem], Field(min_length=1, max_length=20)]
    address: Text(500, 10)
    phone: Phone
    note: Text(500, 0) | None = None
    payment_method: Literal["ON_DELIVERY", "UPI_DEMO"]


class StatusInput(Input):
    status: Literal["ACCEPTED", "DECLINED", "PACKED", "OUT_FOR_DELIVERY", "DELIVERED"]
    total: Annotated[Decimal, Field(gt=0, le=1_000_000, decimal_places=2)] | None = None
    reason: Text(500, 0) | None = None


def _ordered_days(db, medication_ids):
    return dict(db.execute(
        select(MedicineOrderItem.medication_id, func.sum(MedicineOrderItem.days))
        .join(MedicineOrder, MedicineOrder.order_id == MedicineOrderItem.order_id)
        .where(MedicineOrderItem.medication_id.in_(medication_ids),
               MedicineOrder.status.not_in(CLOSED))
        .group_by(MedicineOrderItem.medication_id)).all())


def _prescribed(db, patient_id, lock=False):
    """Medicines from this patient's recent prescriptions, with the days left to order."""
    query = (select(PrescriptionMedication, Prescription.issued_date)
             .join(Prescription, Prescription.prescription_id == PrescriptionMedication.prescription_id)
             .where(Prescription.patient_id == patient_id,
                    Prescription.issued_date >= date.today() - timedelta(days=VALID_DAYS))
             .order_by(Prescription.issued_date.desc(), PrescriptionMedication.medication_id))
    if lock:  # two orders at once must not exceed what was prescribed
        query = query.with_for_update(of=PrescriptionMedication)
    rows = db.execute(query).all()
    used = _ordered_days(db, [m.medication_id for m, _ in rows])
    return [{"medication_id": m.medication_id, "medicine": m.medicine_name, "dosage": m.dosage,
             "frequency": m.frequency, "instructions": m.instructions, "issued_date": issued,
             "days_left": max(0, (m.duration_days or DEFAULT_DAYS) - int(used.get(m.medication_id, 0)))}
            for m, issued in rows]


@router.get("/medicine-orders/available")
def available(db: Db, user=require("medicines.order")):
    return _prescribed(db, user.patient_id)


@router.post("/medicine-orders", status_code=201)
def place(form: OrderInput, db: Db, user=require("medicines.order")):
    if not form.phone:
        raise HTTPException(422, "Enter a phone number for the delivery.")
    if len({i.medication_id for i in form.items}) != len(form.items):
        raise HTTPException(422, "Each medicine can be in an order once.")
    offered = {m["medication_id"]: m for m in _prescribed(db, user.patient_id, lock=True)}
    for item in form.items:
        medicine = offered.get(item.medication_id)
        if medicine is None:
            raise HTTPException(422, "Only medicines from your own prescriptions of the past year "
                                     "can be ordered.")
        if item.days > medicine["days_left"]:
            raise HTTPException(409, f"{medicine['medicine']}: {medicine['days_left']} days are left "
                                     "on this prescription. Ask your doctor for a new one.")
    order = MedicineOrder(patient_id=user.patient_id, **form.model_dump(exclude={"items"}))
    db.add(order)
    db.flush()
    db.add_all(MedicineOrderItem(order_id=order.order_id, **i.model_dump()) for i in form.items)
    db.add(MedicineOrderEvent(order_id=order.order_id, status="PLACED", user_id=user.user_id))
    for pharmacist in db.scalars(select(User.user_id).where(User.role == "PHARMACIST",
                                                            User.status == "ACTIVE")):
        notify.user(db, pharmacist, "MEDICINE_ORDER", "New medicine order",
                    f"Order {order.order_id} is waiting for an answer.")
    audit(db, user, "MEDICINE_ORDER_PLACED", user.patient_id, "medicine_orders", order.order_id)
    return {"order_id": order.order_id, "status": order.status}


@router.get("/medicine-orders")
def orders(user: CurrentUser, db: Db, page: Annotated[Page, Depends(page_params)],
           open: bool = False):
    """A patient's own orders, or every order for a pharmacist."""
    query = (select(MedicineOrder, Patient.first_name, Patient.last_name)
             .join(Patient, Patient.patient_id == MedicineOrder.patient_id)
             .order_by(MedicineOrder.order_id.desc()))
    if "medicines.order" in user.permissions:
        query = query.where(MedicineOrder.patient_id == user.patient_id)
    elif "pharmacy.manage" not in user.permissions:
        raise HTTPException(403, "Your role does not allow this action.")
    if open:
        query = query.where(MedicineOrder.status.not_in((*CLOSED, "DELIVERED")))
    result = paged(db, query, page, lambda r: {
        "order_id": r.MedicineOrder.order_id, "patient": f"{r.first_name} {r.last_name}",
        "status": r.MedicineOrder.status, "address": r.MedicineOrder.address,
        "phone": r.MedicineOrder.phone, "note": r.MedicineOrder.note,
        "payment_method": r.MedicineOrder.payment_method,
        "payment_status": r.MedicineOrder.payment_status,
        "total": f"{r.MedicineOrder.total:.2f}" if r.MedicineOrder.total is not None else None,
        "created_at": utc(r.MedicineOrder.created_at), "items": [], "events": []})
    by_id = {o["order_id"]: o for o in result["items"]}
    for item, medicine, issued, doctor in db.execute(
            select(MedicineOrderItem, PrescriptionMedication, Prescription.issued_date, Doctor)
            .join(PrescriptionMedication,
                  PrescriptionMedication.medication_id == MedicineOrderItem.medication_id)
            .join(Prescription, Prescription.prescription_id == PrescriptionMedication.prescription_id)
            .outerjoin(Doctor, Doctor.provider_id == Prescription.provider_id)
            .where(MedicineOrderItem.order_id.in_(by_id)).order_by(MedicineOrderItem.item_id)):
        by_id[item.order_id]["items"].append({
            "medicine": medicine.medicine_name, "dosage": medicine.dosage,
            "frequency": medicine.frequency, "instructions": medicine.instructions,
            "days": item.days, "issued_date": issued,
            "doctor": doctor.full_name() if doctor else None})
    for event in db.scalars(select(MedicineOrderEvent).where(MedicineOrderEvent.order_id.in_(by_id))
                            .order_by(MedicineOrderEvent.event_id)):
        by_id[event.order_id]["events"].append({
            "status": event.status, "note": event.note, "at": utc(event.created_at)})
    return result


def _locked(db, order_id):
    return found(db.scalar(select(MedicineOrder).where(
        MedicineOrder.order_id == order_id).with_for_update()), "Order")


def _move(db, user, order, status, note=None):
    old, order.status = order.status, status
    db.add(MedicineOrderEvent(order_id=order.order_id, status=status, note=note or None,
                              user_id=user.user_id))
    audit(db, user, "MEDICINE_ORDER_" + status, order.patient_id, "medicine_orders",
          order.order_id, old=old, new=status)
    return {"status": status}


@router.post("/medicine-orders/{order_id}/cancel")
def cancel(order_id: int, db: Db, user=require("medicines.order")):
    order = _locked(db, order_id)
    if order.patient_id != user.patient_id:
        raise HTTPException(404, "Order not found.")
    if order.status not in ("PLACED", "ACCEPTED") or order.payment_status == "RECEIVED":
        raise HTTPException(409, "This order can no longer be cancelled here. Call the pharmacy.")
    return _move(db, user, order, "CANCELLED")


@router.post("/medicine-orders/{order_id}/status")
def advance(order_id: int, form: StatusInput, db: Db, user=require("pharmacy.manage")):
    order = _locked(db, order_id)
    if form.status not in NEXT.get(order.status, ()):
        raise HTTPException(409, "The order has already moved on. Load the page again.")
    if form.status == "ACCEPTED":
        if form.total is None:
            raise HTTPException(422, "Enter the total to pay.")
        order.total = form.total
    if form.status == "DECLINED":
        if not form.reason:
            raise HTTPException(422, "Give the patient a reason.")
        if order.payment_status == "RECEIVED":
            raise HTTPException(409, "This order is already paid.")
    notify.patient(db, order.patient_id, "MEDICINE_ORDER", "Medicine order updated", NEWS[form.status])
    return _move(db, user, order, form.status, form.reason)


@router.post("/medicine-orders/{order_id}/payment-received")
def payment_received(order_id: int, db: Db, user=require("pharmacy.manage")):
    """Always recorded by a person: no payment service is connected."""
    order = _locked(db, order_id)
    if order.total is None or order.status in CLOSED or order.payment_status == "RECEIVED":
        raise HTTPException(409, "No payment is due for this order.")
    order.payment_status = "RECEIVED"
    audit(db, user, "MEDICINE_ORDER_PAID", order.patient_id, "medicine_orders", order_id)
    return {"payment_status": "RECEIVED"}
