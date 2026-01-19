import os
import psycopg2
from psycopg2.extras import RealDictCursor

DEFAULT_RATE = 0.30

def _conn():
    db = os.getenv("DATABASE_URL")
    if not db:
        raise RuntimeError("DATABASE_URL missing")
    return psycopg2.connect(db)

def record_paid_order_and_apply_commission(
    *,
    buyer_user_id: int,
    provider: str,
    provider_payment_id: str,
    amount_cents: int,
    currency: str = "USD",
    commission_rate: float = DEFAULT_RATE,
    activation_sales_threshold_cents: int = 0,   # if >0 => pending until total sales hits threshold
) -> dict:
    """
    - orders unique(provider, provider_payment_id) prevents duplicate order rows
    - influencer_commissions unique(order_id) prevents double commission
    """

    conn = None
    try:
        conn = _conn()
        conn.autocommit = False

        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SET TIME ZONE 'UTC';")

            # 1) Insert or get the order (idempotent)
            cur.execute(
                """
                INSERT INTO billing.orders
                    (buyer_user_id, provider, provider_payment_id, amount_cents, currency, status, updated_at)
                VALUES
                    (%s, %s, %s, %s, %s, 'paid', now())
                ON CONFLICT (provider, provider_payment_id)
                DO UPDATE SET
                    status = 'paid',
                    updated_at = now()
                RETURNING order_id, buyer_user_id, provider, provider_payment_id, amount_cents, currency, status, created_at;
                """,
                (buyer_user_id, provider, provider_payment_id, int(amount_cents), currency.upper()),
            )
            order = cur.fetchone()
            order_id = int(order["order_id"])

            # 2) Find buyer's influencer_code (stored during signup/login)
            cur.execute(
                "SELECT influencer_code FROM auth.users WHERE user_id = %s",
                (buyer_user_id,),
            )
            u = cur.fetchone()
            influencer_code = (u or {}).get("influencer_code")

            if not influencer_code:
                conn.commit()
                return {"success": True, "order": order, "commission": None, "note": "No influencer code on buyer."}

            # 3) Verify code is active (protect against stale codes)
            cur.execute(
                """
                SELECT code, is_active
                FROM auth.influencer_codes
                WHERE LOWER(code) = LOWER(%s)
                LIMIT 1
                """,
                (influencer_code,),
            )
            c = cur.fetchone()
            if not c or not c["is_active"]:
                conn.commit()
                return {"success": True, "order": order, "commission": None, "note": "Influencer code not active/valid."}

            influencer_code = c["code"]  # use canonical casing from DB

            # 4) Calculate commission in cents
            gross = int(amount_cents)
            commission_cents = int(round(gross * float(commission_rate)))

            # 5) Decide commission status (threshold feature)
            # If activation_sales_threshold_cents > 0:
            #   commission is pending until total_sales reaches threshold
            commission_status = "earned"
            if activation_sales_threshold_cents > 0:
                cur.execute(
                    """
                    SELECT total_sales_cents
                    FROM billing.influencer_balances
                    WHERE influencer_code = %s
                    """,
                    (influencer_code,),
                )
                bal = cur.fetchone()
                current_sales = int(bal["total_sales_cents"]) if bal else 0
                if current_sales + gross < activation_sales_threshold_cents:
                    commission_status = "pending"

            # 6) Insert commission ledger row (idempotent by order_id)
            cur.execute(
                """
                INSERT INTO billing.influencer_commissions
                    (order_id, influencer_code, gross_amount_cents, commission_rate, commission_cents, status, updated_at)
                VALUES
                    (%s, %s, %s, %s, %s, %s, now())
                ON CONFLICT (order_id)
                DO NOTHING
                RETURNING commission_id, order_id, influencer_code, gross_amount_cents,
                          commission_rate, commission_cents, status, created_at;
                """,
                (order_id, influencer_code, gross, commission_rate, commission_cents, commission_status),
            )
            commission = cur.fetchone()

            # If already existed (webhook retry), fetch existing one
            if not commission:
                cur.execute(
                    """
                    SELECT commission_id, order_id, influencer_code, gross_amount_cents,
                           commission_rate, commission_cents, status, created_at
                    FROM billing.influencer_commissions
                    WHERE order_id = %s
                    """,
                    (order_id,),
                )
                commission = cur.fetchone()

            # 7) Update balances (fast admin reads)
            pending_add = commission_cents if commission_status == "pending" else 0
            earned_add = commission_cents if commission_status == "earned" else 0

            cur.execute(
                """
                INSERT INTO billing.influencer_balances
                    (influencer_code, usage_count, total_sales_cents, total_commission_cents,
                     pending_commission_cents, earned_commission_cents, updated_at)
                VALUES
                    (%s, 1, %s, %s, %s, %s, now())
                ON CONFLICT (influencer_code)
                DO UPDATE SET
                    usage_count = billing.influencer_balances.usage_count + 1,
                    total_sales_cents = billing.influencer_balances.total_sales_cents + EXCLUDED.total_sales_cents,
                    total_commission_cents = billing.influencer_balances.total_commission_cents + EXCLUDED.total_commission_cents,
                    pending_commission_cents = billing.influencer_balances.pending_commission_cents + EXCLUDED.pending_commission_cents,
                    earned_commission_cents = billing.influencer_balances.earned_commission_cents + EXCLUDED.earned_commission_cents,
                    updated_at = now();
                """,
                (influencer_code, gross, commission_cents, pending_add, earned_add),
            )

            conn.commit()
            return {"success": True, "order": order, "commission": commission}

    except Exception as e:
        if conn:
            conn.rollback()
        return {"success": False, "message": str(e)}
    finally:
        if conn:
            conn.close()
