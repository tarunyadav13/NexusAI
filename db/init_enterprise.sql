CREATE SCHEMA IF NOT EXISTS operations;

CREATE TABLE IF NOT EXISTS operations.support_tickets (
    ticket_id SERIAL PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    department VARCHAR(50) NOT NULL,
    priority VARCHAR(20) DEFAULT 'MEDIUM',
    status VARCHAR(20) DEFAULT 'OPEN',
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO operations.support_tickets (title, department, priority, status) VALUES
('VPN latency spike in APAC region', 'IT', 'HIGH', 'OPEN'),
('Q4 Enterprise SLA renewal review', 'Sales', 'MEDIUM', 'IN_PROGRESS'),
('Warehouse barcode scanner sync failure', 'Operations', 'CRITICAL', 'OPEN');

-- Read-only role for Text-to-SQL
CREATE USER nexus_readonly WITH PASSWORD 'readonly_pass';
GRANT CONNECT ON DATABASE nexus_org TO nexus_readonly;
GRANT USAGE ON SCHEMA humanresources, sales, production, purchasing, person, operations TO nexus_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA humanresources, sales, production, purchasing, person, operations TO nexus_readonly;