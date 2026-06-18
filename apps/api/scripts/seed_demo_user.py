"""Create or reset the local demo admin account."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Organization, OrganizationMember, User, UserRole
from app.security import hash_password

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo12345"
DEMO_FULL_NAME = "Demo User"
DEMO_ORG_NAME = "Demo Org"


async def seed_demo_user() -> None:
    async with SessionLocal() as session:
        result = await session.execute(select(User).where(User.email == DEMO_EMAIL))
        user = result.scalar_one_or_none()

        if user is None:
            org = Organization(name=DEMO_ORG_NAME)
            user = User(
                email=DEMO_EMAIL,
                hashed_password=hash_password(DEMO_PASSWORD),
                full_name=DEMO_FULL_NAME,
            )
            membership = OrganizationMember(organization=org, user=user, role=UserRole.ADMIN)
            session.add_all([org, user, membership])
            await session.commit()
            print("Created demo user.")
        else:
            user.hashed_password = hash_password(DEMO_PASSWORD)
            user.full_name = DEMO_FULL_NAME
            user.is_active = True
            await session.commit()
            print("Reset demo user password.")

        print(f"  Email:    {DEMO_EMAIL}")
        print(f"  Password: {DEMO_PASSWORD}")
        print(f"  Role:     ADMIN ({DEMO_ORG_NAME})")


if __name__ == "__main__":
    asyncio.run(seed_demo_user())
