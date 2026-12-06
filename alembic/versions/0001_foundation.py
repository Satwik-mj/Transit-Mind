"""foundation schema"""
from alembic import op
import sqlalchemy as sa

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("vehicles", sa.Column("vehicle_id", sa.String(64), primary_key=True), sa.Column("vehicle_type", sa.String(64), nullable=False), sa.Column("seated_capacity", sa.Integer(), nullable=False), sa.Column("comfortable_capacity", sa.Integer(), nullable=False), sa.Column("maximum_capacity", sa.Integer(), nullable=False))
    op.create_table("routes", sa.Column("route_id", sa.String(64), primary_key=True), sa.Column("name", sa.String(128), nullable=False))
    op.create_table("stops", sa.Column("stop_id", sa.String(64), primary_key=True), sa.Column("name", sa.String(128), nullable=False), sa.Column("lat", sa.Float(), nullable=False), sa.Column("lon", sa.Float(), nullable=False))
    op.create_table("trip_events", sa.Column("event_id", sa.String(128), primary_key=True), sa.Column("vehicle_id", sa.String(64), nullable=False), sa.Column("route_id", sa.String(64), nullable=False), sa.Column("stop_id", sa.String(64), nullable=False), sa.Column("stop_seq", sa.Integer(), nullable=False), sa.Column("ts", sa.DateTime(timezone=True), nullable=False), sa.Column("boardings", sa.Integer(), nullable=False), sa.Column("alightings", sa.Integer(), nullable=True), sa.Column("ticket_mode", sa.String(16), nullable=False), sa.Column("payload_json", sa.Text(), nullable=False))
    op.create_index("ix_trip_events_vehicle_id", "trip_events", ["vehicle_id"])
    op.create_index("ix_trip_events_stop_id", "trip_events", ["stop_id"])
    op.create_index("ix_trip_events_ts", "trip_events", ["ts"])
    op.create_table("occupancy_readings", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("vehicle_id", sa.String(64), nullable=False), sa.Column("stop_id", sa.String(64), nullable=False), sa.Column("ts", sa.DateTime(timezone=True), nullable=False), sa.Column("occupancy", sa.Integer(), nullable=False), sa.Column("capacity", sa.Integer(), nullable=False), sa.Column("crowd_level", sa.String(16), nullable=False))
    op.create_index("ix_occupancy_readings_vehicle_id", "occupancy_readings", ["vehicle_id"])
    op.create_index("ix_occupancy_readings_stop_id", "occupancy_readings", ["stop_id"])
    op.create_index("ix_occupancy_readings_ts", "occupancy_readings", ["ts"])
    op.create_table("predictions", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("vehicle_id", sa.String(64), nullable=False), sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False), sa.Column("valid_until", sa.DateTime(timezone=True), nullable=False), sa.Column("crowd_pct", sa.Float(), nullable=False), sa.Column("crowd_level", sa.String(16), nullable=False), sa.Column("confidence", sa.Float(), nullable=False), sa.Column("crowd_source", sa.String(16), nullable=False))
    op.create_table("rejected_records", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("received_at", sa.DateTime(timezone=True), nullable=False), sa.Column("vehicle_id", sa.String(64), nullable=True), sa.Column("reason", sa.Text(), nullable=False))
    op.create_table("model_versions", sa.Column("version", sa.String(64), primary_key=True), sa.Column("model_name", sa.String(64), nullable=False), sa.Column("metrics_json", sa.Text(), nullable=False))

def downgrade():
    for t in ["model_versions", "rejected_records", "predictions", "occupancy_readings", "trip_events", "stops", "routes", "vehicles"]:
        op.drop_table(t)
