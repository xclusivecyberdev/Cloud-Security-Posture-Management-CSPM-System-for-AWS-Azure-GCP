#!/usr/bin/env python3
"""
Script to scan cloud accounts
Can be run manually or scheduled via cron
"""
import sys
import os
import asyncio

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from app.services.scanner import ScannerService
from app.core.database import SessionLocal
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def scan_all_accounts():
    """Scan all active cloud accounts"""
    logger.info("Starting scan of all accounts...")

    db = SessionLocal()
    try:
        scanner = ScannerService(db)
        results = await scanner.scan_all_accounts()

        # Print summary
        logger.info("\n" + "="*50)
        logger.info("SCAN SUMMARY")
        logger.info("="*50)

        for result in results:
            if result.get('status') == 'completed':
                logger.info(f"\n✓ Account: {result.get('account_id', 'unknown')}")
                logger.info(f"  Resources scanned: {result.get('resources_scanned', 0)}")
                logger.info(f"  Findings: {result.get('findings_count', 0)}")
                score = result.get('security_score', {})
                logger.info(f"  Security score: {score.get('score', 0)}/100 (Grade: {score.get('grade', 'N/A')})")
            else:
                logger.error(f"\n✗ Account: {result.get('account_id', 'unknown')}")
                logger.error(f"  Error: {result.get('error', 'Unknown error')}")

        logger.info("\n" + "="*50)

    except Exception as e:
        logger.error(f"Scan failed: {e}")
        raise
    finally:
        db.close()


async def scan_single_account(account_id: str):
    """Scan a specific cloud account"""
    logger.info(f"Starting scan of account: {account_id}")

    db = SessionLocal()
    try:
        scanner = ScannerService(db)
        result = await scanner.scan_account(account_id)

        logger.info("\n" + "="*50)
        logger.info("SCAN RESULT")
        logger.info("="*50)
        logger.info(f"Status: {result.get('status')}")
        logger.info(f"Resources scanned: {result.get('resources_scanned', 0)}")
        logger.info(f"Findings: {result.get('findings_count', 0)}")

        if result.get('security_score'):
            score = result['security_score']
            logger.info(f"Security score: {score.get('score', 0)}/100 (Grade: {score.get('grade', 'N/A')})")

        logger.info("="*50)

    except Exception as e:
        logger.error(f"Scan failed: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Scan cloud accounts for security issues")
    parser.add_argument(
        "--account-id",
        help="Scan specific account by ID"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Scan all accounts"
    )

    args = parser.parse_args()

    if args.account_id:
        asyncio.run(scan_single_account(args.account_id))
    elif args.all:
        asyncio.run(scan_all_accounts())
    else:
        parser.print_help()
        sys.exit(1)
