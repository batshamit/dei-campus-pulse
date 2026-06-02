"""Script to initialize database tables and seed test accounts."""

from __future__ import annotations
import logging
import bcrypt
from backend.src.models.database import Base, engine, SessionLocal
from backend.src.models.models import User, Course

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("init_db")


def get_password_hash(password: str) -> str:
    pwd_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(pwd_bytes, salt)
    return hashed.decode('utf-8')


def init_database():
    logger.info("Creating database tables...")
    # Create all tables (works on both SQLite and PostgreSQL)
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables created successfully!")


    # Seeding
    db = SessionLocal()
    try:
        # Check if users already seeded
        student_exists = db.query(User).filter(User.username == "101234").first()
        if not student_exists:
            logger.info("Seeding test users and courses...")
            
            # 1. Create Users
            student = User(
                username="101234",
                password_hash=get_password_hash("password123"),
                full_name="Amit Singh",
                role="student",
                course_codes=["CS101", "EE102"]
            )
            faculty = User(
                username="F8801",
                password_hash=get_password_hash("password123"),
                full_name="Dr. Radhasoami Prasad",
                role="faculty",
                course_codes=["CS101", "EE102", "ME203"]
            )
            admin = User(
                username="admin",
                password_hash=get_password_hash("password123"),
                full_name="System Administrator",
                role="admin",
                course_codes=[]
            )
            
            db.add_all([student, faculty, admin])
            db.commit() # Commit to generate user IDs
            
            # Refresh to fetch IDs
            db.refresh(faculty)
            
            # 2. Create Courses
            cs101 = Course(
                course_code="CS101",
                title="Introduction to Computer Science",
                department="Computer Science",
                coordinator_id=faculty.id
            )
            ee102 = Course(
                course_code="EE102",
                title="Basic Electrical Engineering",
                department="Electrical Engineering",
                coordinator_id=faculty.id
            )
            me203 = Course(
                course_code="ME203",
                title="Engineering Mechanics",
                department="Mechanical Engineering",
                coordinator_id=faculty.id
            )
            
            db.add_all([cs101, ee102, me203])
            db.commit()
            logger.info("Seeding completed successfully!")
        else:
            logger.info("Database already seeded. Skipping.")
    except Exception as e:
        db.rollback()
        logger.error(f"Error during seeding: {e}")
        raise e
    finally:
        db.close()


if __name__ == "__main__":
    init_database()
