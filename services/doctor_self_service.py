"""Doctor screens for their own notifications and availability."""
from datetime import date

from repository.availability_repository import (
    ALL_SLOTS, DAY_NAMES, AvailabilityRepository)
from repository.notification_repository import NotificationRepository
from services.access_control import AccessControl


def _doctor(user_data):
    context = AccessControl.identify(user_data)
    if context.role != "DOCTOR":
        raise PermissionError("Doctor authorization required.")
    return context.provider_id


def _numbers(text, count):
    """'1,3,5' as zero-based indexes, or None when anything is out of range."""
    parts = [part.strip() for part in text.split(",") if part.strip()]
    if not parts or not all(p.isdigit() and 1 <= int(p) <= count for p in parts):
        return None
    return sorted({int(p) - 1 for p in parts})


class DoctorSelfService:

    @staticmethod
    def unread_count(user_data):
        return NotificationRepository.count_unread_for_provider(_doctor(user_data))

    @staticmethod
    def show_notifications(user_data):
        provider_id = _doctor(user_data)
        rows = NotificationRepository.list_for_provider(provider_id)
        print("\n" + "=" * 70)
        print("NOTIFICATIONS")
        print("=" * 70)
        if not rows:
            print("No notifications.")
        for _, status, title, message, created_at in rows:
            marker = "NEW " if status == "UNREAD" else ""
            print(f"\n{marker}{title} ({created_at:%Y-%m-%d %H:%M})")
            print(f"  {message}")
        NotificationRepository.mark_read_for_provider(
            provider_id, [row[0] for row in rows if row[1] == "UNREAD"])
        input("\nPress ENTER to continue...")

    @classmethod
    def availability_menu(cls, user_data):
        provider_id = _doctor(user_data)
        while True:
            current = AvailabilityRepository.get(provider_id)
            upcoming_leave = [d for d in current["leave"] if d >= date.today().isoformat()]
            print("\n" + "=" * 60)
            print("MY AVAILABILITY")
            print("=" * 60)
            print("Days  : " + ", ".join(DAY_NAMES[d] for d in current["days"]))
            print("Hours : " + ", ".join(current["slots"]))
            print("Leave : " + (", ".join(upcoming_leave) or "None"))
            print("=" * 60)
            print("1. Set Working Days")
            print("2. Set Working Hours")
            print("3. Add Leave Date")
            print("4. Remove Leave Date")
            print("5. Back")
            choice = input("\nEnter your choice: ").strip()
            if choice == "5":
                return
            if choice == "1":
                cls._choose(current, "days", DAY_NAMES, range(7))
            elif choice == "2":
                cls._choose(current, "slots", ALL_SLOTS, ALL_SLOTS)
            elif choice in ("3", "4"):
                value = input("Date (YYYY-MM-DD): ").strip()
                try:
                    value = date.fromisoformat(value).isoformat()
                except ValueError:
                    print("\n❌ Invalid date.")
                    continue
                leave = set(current["leave"])
                if choice == "3":
                    if value < date.today().isoformat():
                        print("\n❌ Leave cannot be in the past.")
                        continue
                    leave.add(value)
                elif value in leave:
                    leave.remove(value)
                else:
                    print("\n❌ That date is not marked as leave.")
                    continue
                current["leave"] = sorted(leave)
            else:
                print("\n❌ Invalid Choice.")
                continue
            AvailabilityRepository.save(provider_id, current)
            conflicts = AvailabilityRepository.conflicts(provider_id)
            if conflicts:
                print(f"\n⚠ {conflicts} upcoming appointment(s) fall outside these times. "
                      "They have not been cancelled.")

    @staticmethod
    def _choose(current, key, labels, values):
        values = list(values)
        print()
        for number, label in enumerate(labels, start=1):
            print(f"{number}. {label}")
        picked = _numbers(input("\nNumbers separated by commas: "), len(values))
        if picked is None:
            print("\n❌ Invalid selection. Nothing changed.")
            return
        current[key] = [values[i] for i in picked]
