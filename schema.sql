PRAGMA foreign_keys = ON;

----------------------------------------------------
-- AUTHENTICATION & AUTHORIZATION
----------------------------------------------------

CREATE TABLE users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL
        CHECK (role IN ('PATIENT', 'DOCTOR', 'ORGANIZATION')),
    last_login_at DATETIME,
    status TEXT NOT NULL
CHECK (
    status IN (
        'ACTIVE',
        'INACTIVE',
        'LOCKED'
    )
),

created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

----------------------------------------------------
-- HEALTHCARE CORE
----------------------------------------------------

CREATE TABLE patients (
    patient_id INTEGER PRIMARY KEY AUTOINCREMENT,

    user_id INTEGER UNIQUE,

    mrn TEXT UNIQUE NOT NULL,

    first_name TEXT NOT NULL,
last_name TEXT NOT NULL,
phone TEXT,

allergies TEXT,
medical_history TEXT,

marital_status TEXT,

emergency_contact_name TEXT,
emergency_contact_phone TEXT,
gender TEXT
CHECK (
    gender IN (
        'MALE',
        'FEMALE',
        'OTHER'
    )
),

blood_group TEXT
CHECK (
    blood_group IN (
        'A+','A-',
        'B+','B-',
        'AB+','AB-',
        'O+','O-'
    )
),

created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(user_id)
        REFERENCES users(user_id)
);

CREATE TABLE specialties (
    specialty_id INTEGER PRIMARY KEY AUTOINCREMENT,
    specialty_name TEXT UNIQUE
);


-- Specialties

INSERT INTO specialties (specialty_name)
VALUES
('PHYSICIAN'),
('CARDIOLOGIST'),
('DERMATOLOGIST'),
('NEUROLOGIST'),
('ORTHOPEDIC SURGEON'),
('PEDIATRICIAN'),
('GYNECOLOGIST'),
('OPHTHALMOLOGIST'),
('ENT SPECIALIST'),
('PSYCHIATRIST');


CREATE TABLE providers (
    provider_id INTEGER PRIMARY KEY AUTOINCREMENT,

    user_id INTEGER UNIQUE,

    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,

    specialty_id INTEGER,

    license_number TEXT UNIQUE NOT NULL,

    department_id INTEGER,

    availability TEXT,

    phone TEXT,

    years_of_experience INTEGER,

    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(user_id)
        REFERENCES users(user_id),

    FOREIGN KEY(specialty_id)
        REFERENCES specialties(specialty_id),

    FOREIGN KEY(department_id)
        REFERENCES departments(department_id)
);


CREATE TABLE departments (
    department_id INTEGER PRIMARY KEY AUTOINCREMENT,
    department_name TEXT UNIQUE NOT NULL
);


-- Departments

INSERT INTO departments (department_name)
VALUES
('General Medicine'),
('Cardiology'),
('Dermatology'),
('Neurology'),
('Orthopedics'),
('Pediatrics'),
('Gynecology'),
('Ophthalmology'),
('ENT'),
('Psychiatry');


----------------------------------------------------
-- DOCUMENT MANAGEMENT
----------------------------------------------------

CREATE TABLE healthcare_documents (
    document_id INTEGER PRIMARY KEY AUTOINCREMENT,

    patient_id INTEGER,
    uploaded_by INTEGER,

    document_type TEXT,

    file_name TEXT,
    file_path TEXT,

    mime_type TEXT,
    file_size INTEGER,

    status TEXT,

    uploaded_at DATETIME,

    FOREIGN KEY(patient_id)
        REFERENCES patients(patient_id),

    FOREIGN KEY(uploaded_by)
        REFERENCES users(user_id)
);

CREATE TABLE document_versions (
    version_id INTEGER PRIMARY KEY AUTOINCREMENT,

    document_id INTEGER,

    version_number INTEGER,

    file_path TEXT,

    modified_at DATETIME,

    FOREIGN KEY(document_id)
        REFERENCES healthcare_documents(document_id)
);
----------------------------------------------------
-- APPOINTMENTS
----------------------------------------------------
CREATE TABLE appointments (

    appointment_id INTEGER PRIMARY KEY AUTOINCREMENT,

    patient_id INTEGER NOT NULL,

    provider_id INTEGER,

    appointment_date DATETIME NOT NULL,

    appointment_reason TEXT,

    patient_remarks TEXT,

    status TEXT CHECK(
        status IN (
            'PENDING',
            'APPROVED',
            'REJECTED',
            'CONSULTING',
            'COMPLETED',
            'CANCELLED'
        )
    ) DEFAULT 'PENDING',

    approved_at DATETIME,
    completed_at DATETIME,

    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(patient_id)
    REFERENCES patients(patient_id),

    FOREIGN KEY(provider_id)
    REFERENCES providers(provider_id)
);
----------------------------------------------------
-- CLINICAL CARE
----------------------------------------------------

CREATE TABLE consultations (
    consultation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id INTEGER,
    patient_id INTEGER,
    provider_id INTEGER,

    consultation_datetime DATETIME NOT NULL,

    consultation_summary TEXT,
    symptoms TEXT,
    diagnosis TEXT,
    notes TEXT,

created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(patient_id)
        REFERENCES patients(patient_id),

    FOREIGN KEY(provider_id)
        REFERENCES providers(provider_id),

    FOREIGN KEY(appointment_id)
        REFERENCES appointments(appointment_id)
);

CREATE TABLE prescriptions (
    prescription_id INTEGER PRIMARY KEY AUTOINCREMENT,

    consultation_id INTEGER,

    patient_id INTEGER,
    provider_id INTEGER,

    issued_date DATE,

    FOREIGN KEY(consultation_id)
        REFERENCES consultations(consultation_id),

    FOREIGN KEY(patient_id)
        REFERENCES patients(patient_id),

    FOREIGN KEY(provider_id)
        REFERENCES providers(provider_id)
);

CREATE TABLE prescription_medications (
    medication_id INTEGER PRIMARY KEY AUTOINCREMENT,

    prescription_id INTEGER,

    medicine_name TEXT,

    dosage TEXT,
    frequency TEXT,

    duration_days INTEGER,

    instructions TEXT,

    FOREIGN KEY(prescription_id)
        REFERENCES prescriptions(prescription_id)
);

CREATE TABLE lab_reports (
    report_id INTEGER PRIMARY KEY AUTOINCREMENT,

    patient_id INTEGER,

    consultation_id INTEGER,

    report_name TEXT,

    result_summary TEXT,

    report_date DATE,

    document_id INTEGER,

    FOREIGN KEY(patient_id)
        REFERENCES patients(patient_id),

    FOREIGN KEY(consultation_id)
        REFERENCES consultations(consultation_id),

    FOREIGN KEY(document_id)
        REFERENCES healthcare_documents(document_id)
);
----------------------------------------------------
-- MEDICATION HISTORY
----------------------------------------------------
CREATE TABLE medication_history (

    medication_history_id INTEGER PRIMARY KEY AUTOINCREMENT,

    patient_id INTEGER NOT NULL,

    prescription_id INTEGER,

    medicine_name TEXT,

    dosage TEXT,

    frequency TEXT,

    duration_days INTEGER,

    start_date DATE,

    end_date DATE,

    status TEXT CHECK(
        status IN (
            'ACTIVE',
            'COMPLETED',
            'DISCONTINUED'
        )
    ),

    FOREIGN KEY(patient_id)
    REFERENCES patients(patient_id),

    FOREIGN KEY(prescription_id)
    REFERENCES prescriptions(prescription_id)
);

----------------------------------------------------
-- CLINICAL INTELLIGENCE
----------------------------------------------------

CREATE TABLE clinical_extractions (
    extraction_id INTEGER PRIMARY KEY AUTOINCREMENT,

    document_id INTEGER,
    patient_id INTEGER,

    diagnosis TEXT,

    medications_json TEXT,
    lab_values_json TEXT,
    procedures_json TEXT,

    confidence_score DECIMAL(5,2),

    extracted_at DATETIME,

    FOREIGN KEY(document_id)
        REFERENCES healthcare_documents(document_id),

    FOREIGN KEY(patient_id)
        REFERENCES patients(patient_id)
);

CREATE TABLE risk_assessments (
    risk_id INTEGER PRIMARY KEY AUTOINCREMENT,

    patient_id INTEGER,

    risk_type TEXT,

    score DECIMAL(5,2),

    severity TEXT,

    rationale TEXT,

    generated_at DATETIME,

    FOREIGN KEY(patient_id)
        REFERENCES patients(patient_id)
);

----------------------------------------------------
-- SYMPTOM INTELLIGENCE
----------------------------------------------------

CREATE TABLE specialist_recommendations (
    recommendation_id INTEGER PRIMARY KEY AUTOINCREMENT,

    patient_id INTEGER,

    specialty_id INTEGER,

    confidence_score DECIMAL(5,2),

    rationale TEXT,

    generated_at DATETIME,

    FOREIGN KEY(patient_id)
        REFERENCES patients(patient_id),

    FOREIGN KEY(specialty_id)
        REFERENCES specialties(specialty_id)
);

----------------------------------------------------
-- CARE COORDINATION
----------------------------------------------------

CREATE TABLE referrals (
    referral_id INTEGER PRIMARY KEY AUTOINCREMENT,

    patient_id INTEGER,

    from_provider_id INTEGER,
    to_provider_id INTEGER,

    referral_reason TEXT,

    priority TEXT
CHECK (
    priority IN (
        'LOW',
        'MEDIUM',
        'HIGH',
        'URGENT'
    )
),

status TEXT
CHECK (
    status IN (
        'PENDING',
        'ACCEPTED',
        'COMPLETED',
        'REJECTED'
    )
),

created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(patient_id)
        REFERENCES patients(patient_id),

    FOREIGN KEY(from_provider_id)
        REFERENCES providers(provider_id),

    FOREIGN KEY(to_provider_id)
        REFERENCES providers(provider_id)
);

CREATE TABLE followups (
    followup_id INTEGER PRIMARY KEY AUTOINCREMENT,

    patient_id INTEGER, 
    consultation_id INTEGER,

    provider_id INTEGER,

    followup_date DATE,

    remarks TEXT,

    status TEXT
CHECK (
    status IN (
        'SCHEDULED',
        'COMPLETED',
        'CANCELLED'
    )
),

    FOREIGN KEY(patient_id)
        REFERENCES patients(patient_id),

    FOREIGN KEY(consultation_id)
        REFERENCES consultations(consultation_id),

    FOREIGN KEY(provider_id)
        REFERENCES providers(provider_id)
);

CREATE TABLE care_plans (
    care_plan_id INTEGER PRIMARY KEY AUTOINCREMENT,

    patient_id INTEGER,

    created_by INTEGER,

    title TEXT,

    goal TEXT,

    status TEXT,

    created_at DATETIME,

    FOREIGN KEY(patient_id)
        REFERENCES patients(patient_id),

    FOREIGN KEY(created_by)
        REFERENCES providers(provider_id)
);

----------------------------------------------------
-- CONSENT MANAGEMENT
----------------------------------------------------

CREATE TABLE consents (
    consent_id INTEGER PRIMARY KEY AUTOINCREMENT,

    patient_id INTEGER,

    -- The doctor this consent applies to.
    provider_id INTEGER REFERENCES providers(provider_id),

    consent_type TEXT,

    purpose TEXT,

    status TEXT
CHECK (
    status IN (
        'GRANTED',
        'REVOKED',
        'EXPIRED'
    )
),

    granted_on DATETIME,

    effective_until DATETIME,

    FOREIGN KEY(patient_id)
        REFERENCES patients(patient_id)
);

----------------------------------------------------
-- AUDIT & GOVERNANCE
----------------------------------------------------

CREATE TABLE audit_logs (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,

    user_id INTEGER,

    patient_id INTEGER,

    action TEXT,

    entity_name TEXT,
    entity_id INTEGER,

    old_value TEXT,
    new_value TEXT,

    ip_address TEXT,

    performed_at DATETIME,

    FOREIGN KEY(user_id)
        REFERENCES users(user_id),

    FOREIGN KEY(patient_id)
        REFERENCES patients(patient_id)
);

----------------------------------------------------
-- NOTIFICATIONS
----------------------------------------------------

CREATE TABLE notifications (
    notification_id INTEGER PRIMARY KEY AUTOINCREMENT,

    patient_id INTEGER,

    provider_id INTEGER REFERENCES providers(provider_id),

    notification_type TEXT,

    title TEXT,

    message TEXT,

    status TEXT,

    created_at DATETIME,

    FOREIGN KEY(patient_id)
        REFERENCES patients(patient_id)
);

----------------------------------------------------
-- RAG KNOWLEDGE BASE
----------------------------------------------------

CREATE TABLE knowledge_documents (
    knowledge_doc_id INTEGER PRIMARY KEY AUTOINCREMENT,

    title TEXT,

    source_type TEXT,

    file_path TEXT,

    uploaded_at DATETIME
);

CREATE TABLE document_chunks (
    chunk_id INTEGER PRIMARY KEY AUTOINCREMENT,

    knowledge_doc_id INTEGER,

    chunk_index INTEGER,

    chunk_text TEXT,

    -- Where the text comes from, for citations (NULL when unknown).
    page_start INTEGER,
    page_end INTEGER,
    section TEXT,

    -- ChromaDB vector for this chunk (NULL until embedded).
    vector_store_reference TEXT,
    embedding_model TEXT,
    embedding_dimension INTEGER,
    embedded_at DATETIME,

    FOREIGN KEY(knowledge_doc_id)
        REFERENCES knowledge_documents(knowledge_doc_id)
);

----------------------------------------------------
-- PATIENT DIGITAL TWIN TIMELINE
----------------------------------------------------

CREATE TABLE timeline_events (

    event_id INTEGER PRIMARY KEY AUTOINCREMENT,

    patient_id INTEGER,

    event_type TEXT NOT NULL
    CHECK (
        event_type IN (
            'APPOINTMENT',
            'CONSULTATION',
            'MEDICATION',
            'PRESCRIPTION',
            'LAB_REPORT',
            'REFERRAL',
            'FOLLOWUP',
            'CARE_PLAN',
            'DOCUMENT_UPLOAD',
            'RISK_ASSESSMENT'
        )
    ),

    reference_id INTEGER,

    event_date DATETIME,

    description TEXT,

    created_at DATETIME,

    FOREIGN KEY(patient_id)
    REFERENCES patients(patient_id)
);

CREATE TABLE organizations (

    organization_id INTEGER PRIMARY KEY AUTOINCREMENT,

    user_id INTEGER UNIQUE,

    organization_name TEXT NOT NULL,

    contact_person TEXT,

    phone TEXT,

    email TEXT,

    address TEXT,

    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY(user_id)
        REFERENCES users(user_id)
);

CREATE TABLE organization_providers (

    organization_provider_id INTEGER PRIMARY KEY AUTOINCREMENT,

    organization_id INTEGER NOT NULL,

    provider_id INTEGER NOT NULL,

    employment_type TEXT
    CHECK (
        employment_type IN (
            'FULL_TIME',
            'PART_TIME',
            'VISITING',
            'CONSULTING'
        )
    ),

    joined_on DATE,

    status TEXT
    CHECK (
        status IN (
            'ACTIVE',
            'INACTIVE'
        )
    ),

    FOREIGN KEY (organization_id)
        REFERENCES organizations(organization_id),

    FOREIGN KEY (provider_id)
        REFERENCES providers(provider_id),

    UNIQUE(
        organization_id,
        provider_id
    )
);

CREATE TABLE laboratories (

    laboratory_id INTEGER PRIMARY KEY AUTOINCREMENT,

    organization_id INTEGER,

    laboratory_name TEXT NOT NULL,

    license_number TEXT,

    contact_person TEXT,

    phone TEXT,

    email TEXT,

    address TEXT,

    status TEXT
    CHECK(
        status IN (
            'ACTIVE',
            'INACTIVE'
        )
    ),

    created_at DATETIME
    DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (organization_id)
        REFERENCES organizations(
            organization_id
        )
);

CREATE TABLE organization_departments (

    department_id INTEGER PRIMARY KEY AUTOINCREMENT,

    organization_id INTEGER,

    department_name TEXT,

    description TEXT,

    FOREIGN KEY(organization_id)
        REFERENCES organizations(
            organization_id
        )
);

CREATE TABLE provider_department_map (

    provider_department_id
    INTEGER PRIMARY KEY AUTOINCREMENT,

    provider_id INTEGER,

    department_id INTEGER,

    FOREIGN KEY(provider_id)
        REFERENCES providers(
            provider_id
        ),

    FOREIGN KEY(department_id)
        REFERENCES organization_departments(
            department_id
        )
);

----------------------------------------------------
-- INDEXES
----------------------------------------------------

CREATE INDEX idx_patient_mrn
ON patients(mrn);

CREATE INDEX idx_consultation_patient
ON consultations(patient_id);

CREATE INDEX idx_consultation_provider
ON consultations(provider_id);

CREATE INDEX idx_lab_patient
ON lab_reports(patient_id);

CREATE INDEX idx_referral_patient
ON referrals(patient_id);

CREATE INDEX idx_followup_patient
ON followups(patient_id);

CREATE INDEX idx_document_patient
ON healthcare_documents(patient_id);

CREATE INDEX idx_timeline_patient
ON timeline_events(patient_id);

CREATE INDEX idx_timeline_patient_date
ON timeline_events(
    patient_id,
    event_date
);

CREATE INDEX idx_audit_patient
ON audit_logs(patient_id);

CREATE INDEX idx_audit_user
ON audit_logs(user_id);

CREATE INDEX idx_chunk_document
ON document_chunks(knowledge_doc_id);

-- Patients waiting for a full day with a doctor
CREATE TABLE IF NOT EXISTS waitlist (
    waitlist_id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL REFERENCES patients(patient_id),
    provider_id INTEGER NOT NULL REFERENCES providers(provider_id),
    wanted_date DATE NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('WAITING', 'BOOKED', 'CANCELLED')),
    created_at DATETIME
);
