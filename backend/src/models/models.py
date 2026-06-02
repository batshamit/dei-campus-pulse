"""SQLAlchemy database models for Users, Courses, Document Ledger, and Chat Logs.

Uses standard types compatible with both SQLite and PostgreSQL.
"""

from __future__ import annotations
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, JSON, Text
from sqlalchemy.orm import relationship
from backend.src.models.database import Base


def generate_uuid() -> str:
    """Helper to generate a UUID string."""
    return str(uuid.uuid4())


class User(Base):
    """User accounts representing students, faculty, or system administrators."""
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    username = Column(String(50), unique=True, nullable=False, index=True) # Roll Number or Staff ID
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(100), nullable=False)
    role = Column(String(20), nullable=False, default="student") # student | faculty | admin
    course_codes = Column(JSON, nullable=False, default=list) # e.g. ["CS101", "EE102"]
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    assigned_courses = relationship("Course", back_populates="coordinator", foreign_keys="[Course.coordinator_id]")
    uploaded_documents = relationship("DocumentLedger", back_populates="uploader")
    chat_logs = relationship("ConversationLog", back_populates="user")


class Course(Base):
    """Course catalogue in the university system."""
    __tablename__ = "courses"

    course_code = Column(String(20), primary_key=True, index=True) # e.g. CS101, EE102
    title = Column(String(200), nullable=False)
    department = Column(String(100), nullable=False)
    coordinator_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    # Relationships
    coordinator = relationship("User", back_populates="assigned_courses", foreign_keys=[coordinator_id])
    documents = relationship("DocumentLedger", back_populates="course")


class DocumentLedger(Base):
    """Tracks uploaded teaching materials, syllabus, and university policies."""
    __tablename__ = "document_ledger"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    filename = Column(String(255), nullable=False)
    course_code = Column(String(20), ForeignKey("courses.course_code", ondelete="CASCADE"), nullable=True)
    source_type = Column(String(50), nullable=False, default="course_materials") # course_materials | academic_rules | web_cache | social_notifications
    size_bytes = Column(Integer, nullable=False, default=0)
    chunk_count = Column(Integer, nullable=False, default=0)
    sha256 = Column(String(64), nullable=False)
    uploader_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    status = Column(String(20), nullable=False, default="pending") # pending | processing | indexed | failed
    error = Column(Text, nullable=True)
    uploaded_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    course = relationship("Course", back_populates="documents")
    uploader = relationship("User", back_populates="uploaded_documents")


class ConversationLog(Base):
    """Logs conversation exchanges, citations, and ratings."""
    __tablename__ = "conversation_logs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    session_id = Column(String(36), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True) # NULL for anonymous public sessions
    role = Column(String(20), nullable=False) # user | assistant
    query = Column(Text, nullable=True)
    response = Column(Text, nullable=True)
    persona = Column(String(30), nullable=False, default="default") # newcomer | evaluator | speed_runner | default
    retrieved_chunks = Column(JSON, nullable=False, default=list) # Array of citations with score & chunk meta
    rating = Column(Integer, nullable=True) # -1 = Thumbs Down, 1 = Thumbs Up
    feedback = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="chat_logs")
