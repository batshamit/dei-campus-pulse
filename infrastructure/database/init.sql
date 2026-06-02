-- DEI Campus Pulse — Postgres Schema Bootstrap
-- Establishes the tables under 'dei_campus_pulse' database.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";   -- for gen_random_uuid()
CREATE EXTENSION IF NOT EXISTS "citext";

-- ---------- Users Table ----------
-- Authenticates Students, Faculty, and Administrators.
CREATE TABLE IF NOT EXISTS users (
    id            UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
    username      CITEXT        NOT NULL UNIQUE, -- Students use Roll Number, Staff use Staff ID
    password_hash TEXT          NOT NULL,
    full_name     TEXT          NOT NULL,
    role          TEXT          NOT NULL DEFAULT 'student', -- student | faculty | admin
    course_codes  TEXT[]        NOT NULL DEFAULT '{}', -- List of enrolled/assigned courses (e.g., {'CS101', 'EE102'})
    created_at    TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ   NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS users_username_idx ON users (username);
CREATE INDEX IF NOT EXISTS users_role_idx ON users (role);

-- ---------- Courses Table ----------
-- Catalogue of active courses in the university.
CREATE TABLE IF NOT EXISTS courses (
    course_code   TEXT          PRIMARY KEY, -- Unique key (e.g. CS101, EE102)
    title         TEXT          NOT NULL,
    department    TEXT          NOT NULL,
    coordinator_id UUID         REFERENCES users(id) ON DELETE SET NULL,
    created_at    TIMESTAMPTZ   NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS courses_code_idx ON courses (course_code);

-- ---------- Document Ledger Table ----------
-- Tracks uploaded syllabus, rules, and guidelines documents.
CREATE TABLE IF NOT EXISTS document_ledger (
    id            UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
    filename      TEXT          NOT NULL,
    course_code   TEXT          REFERENCES courses(course_code) ON DELETE CASCADE, -- NULL means general university policy
    source_type   TEXT          NOT NULL DEFAULT 'course_materials', -- course_materials | academic_rules | web_cache | social_notifications
    size_bytes    BIGINT        NOT NULL DEFAULT 0,
    chunk_count   INT           NOT NULL DEFAULT 0,
    sha256        TEXT          NOT NULL,
    uploader_id   UUID          REFERENCES users(id) ON DELETE SET NULL,
    status        TEXT          NOT NULL DEFAULT 'pending', -- pending | processing | indexed | failed
    error         TEXT,
    uploaded_at   TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ   NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS doc_ledger_course_idx ON document_ledger (course_code);
CREATE INDEX IF NOT EXISTS doc_ledger_source_idx ON document_ledger (source_type);
CREATE INDEX IF NOT EXISTS doc_ledger_status_idx ON document_ledger (status);

-- ---------- Conversation Logs Table ----------
-- Stores chat history sessions, message interactions, retrieved vector references, and user ratings.
CREATE TABLE IF NOT EXISTS conversation_logs (
    id            UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id    UUID          NOT NULL,
    user_id       UUID          REFERENCES users(id) ON DELETE CASCADE, -- NULL represents anonymous public sessions
    role          TEXT          NOT NULL, -- user | assistant
    query         TEXT,
    response      TEXT,
    persona       TEXT          DEFAULT 'default', -- newcomer | evaluator | speed_runner | default
    retrieved_chunks JSONB      DEFAULT '[]', -- Array of retrieved vector citations with score metadata
    rating        INT           CHECK (rating IN (-1, 1)), -- -1 = Thumbs Down, 1 = Thumbs Up
    feedback      TEXT,
    created_at    TIMESTAMPTZ   NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS conv_logs_session_idx ON conversation_logs (session_id);
CREATE INDEX IF NOT EXISTS conv_logs_user_idx ON conversation_logs (user_id);

-- ---------- Seeding Test Accounts ----------
-- Password hashes use bcrypt with 12 rounds for 'password123'
-- In a real app, these are rotated, but standard seeding is provided for development testing.
INSERT INTO users (username, password_hash, full_name, role, course_codes)
VALUES 
    ('101234', '$2b$12$Z0Gv6.B03.Ff.jC223C7vOzV.yP62/z1P6tE58h9H9d1H.6yB5n02', 'Amit Singh', 'student', '{"CS101", "EE102"}'),
    ('F8801', '$2b$12$Z0Gv6.B03.Ff.jC223C7vOzV.yP62/z1P6tE58h9H9d1H.6yB5n02', 'Dr. Radhasoami Prasad', 'faculty', '{"CS101", "EE102", "ME203"}'),
    ('admin', '$2b$12$Z0Gv6.B03.Ff.jC223C7vOzV.yP62/z1P6tE58h9H9d1H.6yB5n02', 'System Administrator', 'admin', '{}')
ON CONFLICT (username) DO NOTHING;

-- Seed testing courses
INSERT INTO courses (course_code, title, department, coordinator_id)
VALUES
    ('CS101', 'Introduction to Computer Science', 'Computer Science', (SELECT id FROM users WHERE username = 'F8801')),
    ('EE102', 'Basic Electrical Engineering', 'Electrical Engineering', (SELECT id FROM users WHERE username = 'F8801')),
    ('ME203', 'Engineering Mechanics', 'Mechanical Engineering', (SELECT id FROM users WHERE username = 'F8801'))
ON CONFLICT (course_code) DO NOTHING;
