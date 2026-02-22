import sys
import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# 이 파일 기준으로 상위 경로를 PYTHONPATH에 추가
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from core.config import settings
from backend.db.base import Base
from backend.db import models 
print("METADATA TABLES =", sorted(Base.metadata.tables.keys()))


config = context.config

# .ini 파일에서 로깅 설정 읽기
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Alembic이 참조할 metadata
target_metadata = Base.metadata  # 중요![web:411][web:408]

def run_migrations_offline() -> None:
    url = settings.DB_URL
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online() -> None:
    print("DB_URL repr =", repr(settings.DB_URL))
    print("DB_URL raw  =", settings.DB_URL)

    configuration = config.get_section(config.config_ini_section)
    configuration["sqlalchemy.url"] = settings.DB_URL

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()