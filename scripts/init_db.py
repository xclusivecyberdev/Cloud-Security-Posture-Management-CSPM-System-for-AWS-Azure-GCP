#!/usr/bin/env python3
"""
Database initialization script
Creates all tables and optionally seeds sample data
"""
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from app.core.database import engine, init_db
from app.models.database import Base, Organization, User, CloudProvider
from sqlalchemy.orm import Session
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def initialize_database(seed_data: bool = False):
    """Initialize database and optionally seed with sample data"""
    logger.info("Creating database tables...")

    try:
        # Create all tables
        Base.metadata.create_all(bind=engine)
        logger.info("✓ Database tables created successfully")

        if seed_data:
            logger.info("Seeding sample data...")
            with Session(engine) as session:
                # Create default organization
                org = Organization(
                    name="Default Organization",
                    description="Default organization for testing",
                    settings={}
                )
                session.add(org)
                session.commit()
                logger.info(f"✓ Created organization: {org.name} (ID: {org.id})")

        logger.info("✓ Database initialization complete")

    except Exception as e:
        logger.error(f"✗ Database initialization failed: {e}")
        raise


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Initialize CSPM database")
    parser.add_argument(
        "--seed",
        action="store_true",
        help="Seed database with sample data"
    )

    args = parser.parse_args()

    initialize_database(seed_data=args.seed)
