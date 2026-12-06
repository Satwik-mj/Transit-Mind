"""stage 3 ingestion quality fields and indexes"""
from alembic import op
import sqlalchemy as sa

revision = "0002_stage3_ingestion"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("occupancy_readings", sa.Column("alighting_source", sa.String(32), nullable=False, server_default="TICKETING"))
    op.add_column("occupancy_readings", sa.Column("alighting_confidence", sa.Float(), nullable=False, server_default="1.0"))
    op.add_column("occupancy_readings", sa.Column("data_quality", sa.String(32), nullable=False, server_default="VALID"))
    op.create_index("ix_occupancy_readings_vehicle_ts", "occupancy_readings", ["vehicle_id", "ts"])
    op.create_index("ix_occupancy_readings_stop_ts", "occupancy_readings", ["stop_id", "ts"])
    op.create_index("ix_trip_events_vehicle_ts", "trip_events", ["vehicle_id", "ts"])
    op.create_index("ix_trip_events_stop_ts", "trip_events", ["stop_id", "ts"])

def downgrade():
    op.drop_index("ix_trip_events_stop_ts", table_name="trip_events")
    op.drop_index("ix_trip_events_vehicle_ts", table_name="trip_events")
    op.drop_index("ix_occupancy_readings_stop_ts", table_name="occupancy_readings")
    op.drop_index("ix_occupancy_readings_vehicle_ts", table_name="occupancy_readings")
    op.drop_column("occupancy_readings", "data_quality")
    op.drop_column("occupancy_readings", "alighting_confidence")
    op.drop_column("occupancy_readings", "alighting_source")
