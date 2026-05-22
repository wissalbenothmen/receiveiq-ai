-- ReceiveIQ AI – PostgreSQL migration V001
-- Tables: docks, users, vendors, purchase_orders, purchase_order_lines,
--         shipments, shipment_documents, receiving_lines, damage_assessments,
--         vendor_compliance, putaway_instructions, temperature_logs, audit_logs

-- ─── Enums ───────────────────────────────────────────────────────────────────

CREATE TYPE user_role AS ENUM (
    'clerk','inspector','manager','procurement','controller','admin','director'
);

CREATE TYPE shipment_status AS ENUM (
    'scheduled','in_progress','completed','discrepancy','rejected','quarantine'
);

CREATE TYPE po_status AS ENUM (
    'open','partially_received','received','closed','cancelled'
);

CREATE TYPE discrepancy_type AS ENUM (
    'none','over_shipment','under_shipment','substitution','damaged','wrong_sku'
);

CREATE TYPE discrepancy_severity AS ENUM (
    'none','minor','major','critical'
);

CREATE TYPE damage_type AS ENUM (
    'none','crush','puncture','moisture','temperature','contamination','other'
);

CREATE TYPE damage_action AS ENUM (
    'accept','accept_with_reserve','reject'
);

CREATE TYPE document_type AS ENUM (
    'bill_of_lading','packing_list','purchase_order','sscc_label','other'
);

CREATE TYPE document_status AS ENUM (
    'pending','processing','completed','failed','needs_review'
);

CREATE TYPE putaway_status AS ENUM (
    'pending','in_progress','completed','cancelled'
);

-- ─── Tables ──────────────────────────────────────────────────────────────────

CREATE TABLE docks (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    warehouse_id     UUID        NOT NULL,
    dock_number      VARCHAR(20) NOT NULL,
    dock_name        VARCHAR(100),
    is_active        VARCHAR(5)  NOT NULL DEFAULT 'true',
    current_shipment_id UUID,
    temp_sensor_id   VARCHAR(100),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_docks_warehouse ON docks(warehouse_id);

CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           VARCHAR(255) NOT NULL UNIQUE,
    hashed_password VARCHAR(255) NOT NULL,
    full_name       VARCHAR(255) NOT NULL,
    role            user_role   NOT NULL DEFAULT 'clerk',
    company_id      UUID        NOT NULL,
    dock_ids        JSONB,
    is_active       VARCHAR(5)  NOT NULL DEFAULT 'true',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_users_email      ON users(email);
CREATE INDEX idx_users_company    ON users(company_id);

CREATE TABLE vendors (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vendor_code      VARCHAR(50)  NOT NULL UNIQUE,
    name             VARCHAR(255) NOT NULL,
    contact_email    VARCHAR(255),
    compliance_score FLOAT        NOT NULL DEFAULT 100.0,
    compliance_tier  VARCHAR(5)   NOT NULL DEFAULT 'A',
    alert_threshold  FLOAT        NOT NULL DEFAULT 70.0,
    is_active        VARCHAR(5)   NOT NULL DEFAULT 'true',
    created_at       TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_vendors_code ON vendors(vendor_code);

CREATE TABLE purchase_orders (
    id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    po_number              VARCHAR(50) NOT NULL UNIQUE,
    vendor_id              UUID        NOT NULL,
    company_id             UUID        NOT NULL,
    status                 po_status   NOT NULL DEFAULT 'open',
    expected_delivery_date DATE,
    total_lines            INT         NOT NULL DEFAULT 0,
    received_lines         INT         NOT NULL DEFAULT 0,
    notes                  TEXT,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_po_number    ON purchase_orders(po_number);
CREATE INDEX idx_po_vendor    ON purchase_orders(vendor_id);
CREATE INDEX idx_po_company   ON purchase_orders(company_id);

CREATE TABLE purchase_order_lines (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    po_id        UUID        NOT NULL,
    line_number  INT         NOT NULL,
    sku          VARCHAR(100) NOT NULL,
    gtin         VARCHAR(20),
    description  TEXT        NOT NULL,
    ordered_qty  FLOAT       NOT NULL,
    received_qty FLOAT       NOT NULL DEFAULT 0.0,
    uom          VARCHAR(20) NOT NULL DEFAULT 'EA',
    unit_cost    FLOAT,
    lot_number   VARCHAR(100),
    expiry_date  DATE,
    storage_zone VARCHAR(50),
    is_cold_chain VARCHAR(5) NOT NULL DEFAULT 'false',
    temp_min_c   FLOAT,
    temp_max_c   FLOAT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_pol_po  ON purchase_order_lines(po_id);
CREATE INDEX idx_pol_sku ON purchase_order_lines(sku);

CREATE TABLE shipments (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shipment_number      VARCHAR(50)     NOT NULL UNIQUE,
    dock_id              UUID            NOT NULL,
    vendor_id            UUID            NOT NULL,
    company_id           UUID            NOT NULL,
    created_by           UUID            NOT NULL,
    status               shipment_status NOT NULL DEFAULT 'scheduled',
    carrier_name         VARCHAR(255),
    bol_number           VARCHAR(100),
    pro_number           VARCHAR(100),
    trailer_number       VARCHAR(50),
    seal_number          VARCHAR(50),
    scheduled_at         TIMESTAMPTZ,
    arrived_at           TIMESTAMPTZ,
    unloaded_at          TIMESTAMPTZ,
    putaway_completed_at TIMESTAMPTZ,
    total_po_lines       INT             NOT NULL DEFAULT 0,
    lines_verified       INT             NOT NULL DEFAULT 0,
    discrepancy_count    INT             NOT NULL DEFAULT 0,
    damage_score         FLOAT,
    overall_result       VARCHAR(30),
    wms_synced           VARCHAR(5)      NOT NULL DEFAULT 'false',
    notes                TEXT,
    created_at           TIMESTAMPTZ     NOT NULL DEFAULT now(),
    updated_at           TIMESTAMPTZ     NOT NULL DEFAULT now()
);

CREATE INDEX idx_shipments_number  ON shipments(shipment_number);
CREATE INDEX idx_shipments_dock    ON shipments(dock_id);
CREATE INDEX idx_shipments_vendor  ON shipments(vendor_id);
CREATE INDEX idx_shipments_company ON shipments(company_id);
CREATE INDEX idx_shipments_status  ON shipments(status);

CREATE TABLE shipment_documents (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shipment_id       UUID            NOT NULL,
    uploaded_by       UUID            NOT NULL,
    document_type     document_type   NOT NULL,
    filename          VARCHAR(255)    NOT NULL,
    blob_url          TEXT,
    file_size_bytes   INT,
    page_count        INT,
    ocr_raw           JSONB,
    ocr_parsed        JSONB,
    ocr_confidence    FLOAT,
    low_confidence_fields JSONB,
    processing_status document_status NOT NULL DEFAULT 'pending',
    processing_error  TEXT,
    created_at        TIMESTAMPTZ     NOT NULL DEFAULT now()
);

CREATE INDEX idx_ship_docs_shipment ON shipment_documents(shipment_id);

CREATE TABLE receiving_lines (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shipment_id          UUID                 NOT NULL,
    po_line_id           UUID,
    sku                  VARCHAR(100)         NOT NULL,
    gtin                 VARCHAR(20),
    description          TEXT                 NOT NULL,
    ordered_qty          FLOAT                NOT NULL DEFAULT 0.0,
    received_qty         FLOAT                NOT NULL DEFAULT 0.0,
    variance_qty         FLOAT                NOT NULL DEFAULT 0.0,
    variance_pct         FLOAT                NOT NULL DEFAULT 0.0,
    discrepancy_type     discrepancy_type     NOT NULL DEFAULT 'none',
    discrepancy_severity discrepancy_severity NOT NULL DEFAULT 'none',
    lot_number           VARCHAR(100),
    expiry_date          DATE,
    gtin_validated       VARCHAR(5)           NOT NULL DEFAULT 'false',
    voice_confirmed      VARCHAR(5)           NOT NULL DEFAULT 'false',
    override_reason      TEXT,
    override_by          UUID,
    created_at           TIMESTAMPTZ          NOT NULL DEFAULT now()
);

CREATE INDEX idx_rl_shipment  ON receiving_lines(shipment_id);
CREATE INDEX idx_rl_po_line   ON receiving_lines(po_line_id);
CREATE INDEX idx_rl_sku       ON receiving_lines(sku);

CREATE TABLE damage_assessments (
    id                      UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    shipment_id             UUID        NOT NULL,
    receiving_line_id       UUID,
    assessed_by             UUID        NOT NULL,
    photo_urls              JSONB,
    damage_type             damage_type NOT NULL,
    severity_score          FLOAT       NOT NULL DEFAULT 0.0,
    recommended_action      damage_action NOT NULL,
    gpt_reasoning           TEXT,
    affected_skus           JSONB,
    affected_qty            FLOAT,
    insurance_claim_eligible VARCHAR(5) NOT NULL DEFAULT 'false',
    override_action         VARCHAR(20),
    override_by             UUID,
    override_reason         TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_da_shipment ON damage_assessments(shipment_id);

CREATE TABLE vendor_compliance (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vendor_id             UUID        NOT NULL,
    shipment_id           UUID        NOT NULL,
    period_start          DATE        NOT NULL,
    period_end            DATE        NOT NULL,
    on_time_delivery      VARCHAR(5)  NOT NULL DEFAULT 'true',
    qty_accuracy_score    FLOAT       NOT NULL DEFAULT 100.0,
    label_compliance_score FLOAT      NOT NULL DEFAULT 100.0,
    damage_rate           FLOAT       NOT NULL DEFAULT 0.0,
    composite_score       FLOAT       NOT NULL DEFAULT 100.0,
    compliance_tier       VARCHAR(5)  NOT NULL DEFAULT 'A',
    calculated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_vc_vendor   ON vendor_compliance(vendor_id);
CREATE INDEX idx_vc_shipment ON vendor_compliance(shipment_id);

CREATE TABLE putaway_instructions (
    id                   UUID           PRIMARY KEY DEFAULT gen_random_uuid(),
    shipment_id          UUID           NOT NULL,
    receiving_line_id    UUID,
    sku                  VARCHAR(100)   NOT NULL,
    description          TEXT,
    quantity             FLOAT          NOT NULL,
    uom                  VARCHAR(20)    NOT NULL DEFAULT 'EA',
    location_code        VARCHAR(50)    NOT NULL,
    zone                 VARCHAR(50),
    storage_type         VARCHAR(50),
    fifo_fefo_date       DATE,
    is_cross_dock        VARCHAR(5)     NOT NULL DEFAULT 'false',
    cross_dock_order_id  VARCHAR(100),
    estimated_cost_saving FLOAT,
    status               putaway_status NOT NULL DEFAULT 'pending',
    completed_by         UUID,
    completed_at         TIMESTAMPTZ,
    created_at           TIMESTAMPTZ    NOT NULL DEFAULT now()
);

CREATE INDEX idx_pi_shipment ON putaway_instructions(shipment_id);

CREATE TABLE temperature_logs (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    shipment_id       UUID        NOT NULL,
    sku               VARCHAR(100),
    logger_id         VARCHAR(100),
    readings          JSONB,
    min_temp_c        FLOAT,
    max_temp_c        FLOAT,
    mean_kinetic_temp_c FLOAT,
    required_min_c    FLOAT,
    required_max_c    FLOAT,
    excursion_detected VARCHAR(5) NOT NULL DEFAULT 'false',
    excursion_details JSONB,
    dwell_minutes     FLOAT,
    dwell_exceeded    VARCHAR(5)  NOT NULL DEFAULT 'false',
    quarantine_applied VARCHAR(5) NOT NULL DEFAULT 'false',
    recorded_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_tl_shipment ON temperature_logs(shipment_id);

CREATE TABLE audit_logs (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       UUID,
    shipment_id   UUID,
    action        VARCHAR(100) NOT NULL,
    resource_type VARCHAR(50)  NOT NULL,
    resource_id   VARCHAR(100),
    details       JSONB,
    ai_reasoning  TEXT,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_al_user      ON audit_logs(user_id);
CREATE INDEX idx_al_shipment  ON audit_logs(shipment_id);
CREATE INDEX idx_al_action    ON audit_logs(action);
CREATE INDEX idx_al_created   ON audit_logs(created_at);

-- ─── Auto-update triggers ────────────────────────────────────────────────────

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_vendors_updated_at
    BEFORE UPDATE ON vendors
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_po_updated_at
    BEFORE UPDATE ON purchase_orders
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_shipments_updated_at
    BEFORE UPDATE ON shipments
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
