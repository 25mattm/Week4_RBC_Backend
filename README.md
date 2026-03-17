# Week3_RBC_Backend

**Track B – RBC Mini Banking Backend**  
FastAPI + SQLAlchemy ORM + MySQL

---

## Setup

### 1. Import the Database

```bash
mysql -u root -p < RBC_Db.sql
```

This creates the `rbc_banking_week3` database with all tables and seed data.

### 2. Configure Environment

Copy `.env.example` to `.env` and fill in your MySQL credentials:

```bash
cp .env.example .env
```

Edit `.env`:
```
DB_USER=root
DB_PASSWORD=your_password
DB_HOST=localhost
DB_PORT=3306
DB_NAME=rbc_banking_week3
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the Application

```bash
uvicorn main:app --reload
```

The API will be available at `http://127.0.0.1:8000`  
Swagger UI: `http://127.0.0.1:8000/docs`

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/accounts` | Filter accounts by type and status |
| GET | `/accounts/paged` | Offset-based pagination |
| GET | `/accounts/cursor` | Cursor-based pagination |
| POST | `/transfers` | Create a transfer between accounts |
| GET | `/transfers/{id}` | Get transfer details with ledger entries |
| GET | `/accounts/{id}/ledger` | Get ledger history for an account |
| GET | `/analytics/high-activity-customers/orm` | Top 5 customers by activity (ORM) |
| GET | `/analytics/high-activity-customers/sql` | Top 5 customers by activity (Raw SQL) |

---

## Pagination: Cursor vs Offset

**Offset-based pagination** works by skipping a fixed number of rows (`OFFSET 50 LIMIT 10`). This is simple but has a known scaling problem: as offset grows, the database must scan and discard all preceding rows on every request, which gets progressively slower on large tables.

**Cursor-based pagination** avoids this entirely. Instead of skipping rows, it remembers *where you left off* using a stable position — in this case `(created_at, id)`. The next page query becomes a simple `WHERE (created_at, id) > (cursor_ts, cursor_id)`, which can use an index directly. There is no scanning of prior rows regardless of how deep into the dataset you paginate. This is why cursor pagination is standard in production banking APIs and high-traffic systems.

---

## Connection Pooling

The SQLAlchemy engine is configured in `database.py` with:

```python
engine = create_engine(
    DATABASE_URL,
    pool_size=10,        # Persistent connections kept ready
    max_overflow=20,     # Burst capacity beyond pool_size
    pool_pre_ping=True,  # Validate connections before use
    pool_recycle=3600,   # Recycle connections hourly
)
```
