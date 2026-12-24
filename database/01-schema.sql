CREATE SCHEMA demo;
CREATE TABLE demo.orders (
    order_id text NOT NULL,
    version integer NOT NULL CHECK (version > 0),
    amount numeric(12,2) NOT NULL CHECK (amount >= 0),
    status text NOT NULL CHECK (status IN ('Completed','Cancelled','Pending')),
    business_at timestamptz NOT NULL,
    PRIMARY KEY (order_id, version)
);
CREATE TABLE demo.refunds (
    refund_id text PRIMARY KEY,
    order_id text NOT NULL,
    amount numeric(12,2) NOT NULL CHECK (amount >= 0),
    status text NOT NULL CHECK (status IN ('Completed','Cancelled','Pending')),
    business_at timestamptz NOT NULL
);
CREATE TABLE demo.internal_notes (content text);
INSERT INTO demo.internal_notes VALUES ('Synthetic restricted row');
