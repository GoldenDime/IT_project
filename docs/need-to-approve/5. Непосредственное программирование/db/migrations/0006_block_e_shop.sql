-- 0006. Block E: shop (FT-17..FT-20) and the order basis of point movements.
SET search_path = mai;

-- 16. Product ---------------------------------------------------------------
CREATE TABLE products (
    id          integer       GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        varchar(100)  NOT NULL,
    description varchar(2000) NOT NULL DEFAULT '',
    photo_path  varchar(255)  NOT NULL DEFAULT 'no-photo.png',
    price       integer       NOT NULL,
    stock       integer       NOT NULL,
    on_sale     boolean       NOT NULL DEFAULT true,
    CONSTRAINT products_name_not_blank   CHECK (btrim(name) <> ''),
    CONSTRAINT products_price_positive   CHECK (price > 0),
    CONSTRAINT products_stock_non_negative CHECK (stock >= 0)
);

-- 17. Order -----------------------------------------------------------------
CREATE TABLE orders (
    id             bigint  GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pickup_code    char(6) NOT NULL,
    purchase_price integer NOT NULL,
    student_id     bigint  NOT NULL REFERENCES students (id) ON DELETE RESTRICT,
    product_id     integer NOT NULL REFERENCES products (id) ON DELETE RESTRICT,
    request_id     uuid    NOT NULL,   -- idempotency key from the client (TS-4)
    CONSTRAINT orders_pickup_code_key UNIQUE (pickup_code),
    CONSTRAINT orders_request_id_key UNIQUE (request_id),
    -- 6 chars, upper case, no look-alikes 0 O 1 I L (FT-17 / classification)
    CONSTRAINT orders_pickup_code_format CHECK (pickup_code ~ '^[A-HJKMNP-Z2-9]{6}$'),
    CONSTRAINT orders_price_positive CHECK (purchase_price > 0)
);
CREATE INDEX orders_student_idx ON orders (student_id);   -- «my orders» (FT-18)
CREATE INDEX orders_product_idx ON orders (product_id);   -- sales by product (metrics)

CREATE TRIGGER orders_immutable BEFORE UPDATE OR DELETE ON orders
    FOR EACH ROW EXECUTE FUNCTION deny_modification();

-- 18. Order event -----------------------------------------------------------
CREATE TABLE order_events (
    id          bigint           GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id    bigint           NOT NULL REFERENCES orders (id) ON DELETE RESTRICT,
    event_type  order_event_type NOT NULL,
    occurred_at timestamptz      NOT NULL DEFAULT now(),
    user_id     bigint           NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
    -- also the index «events of an order»
    CONSTRAINT order_events_order_type_key UNIQUE (order_id, event_type)
);
CREATE INDEX order_events_type_time_idx ON order_events (event_type, occurred_at); -- metrics

CREATE TRIGGER order_events_immutable BEFORE UPDATE OR DELETE ON order_events
    FOR EACH ROW EXECUTE FUNCTION deny_modification();

-- Order basis of a movement -------------------------------------------------
ALTER TABLE point_movements
    ADD COLUMN order_id bigint REFERENCES orders (id) ON DELETE RESTRICT,
    ADD CONSTRAINT point_movements_order_key UNIQUE (order_id),
    ADD CONSTRAINT point_movements_one_basis CHECK (num_nonnulls(attendance_id, order_id) = 1);

CREATE OR REPLACE FUNCTION movement_student(m point_movements) RETURNS bigint
LANGUAGE sql STABLE AS $$
    SELECT coalesce(
        (SELECT student_id FROM mai.attendances WHERE id = m.attendance_id),
        (SELECT student_id FROM mai.orders      WHERE id = m.order_id))
$$;

-- Payment amount = -purchase price (rule from ER v2.0).
CREATE FUNCTION point_movements_check_order() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.order_id IS NOT NULL
       AND NEW.amount <> -(SELECT purchase_price FROM orders WHERE id = NEW.order_id) THEN
        RAISE EXCEPTION 'payment must equal minus the purchase price' USING ERRCODE = 'MA024';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER point_movements_check_order BEFORE INSERT ON point_movements
    FOR EACH ROW EXECUTE FUNCTION point_movements_check_order();

-- Every order has the «placed» event and a payment movement: checked at COMMIT.
CREATE FUNCTION orders_check_complete() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM order_events WHERE order_id = NEW.id AND event_type = 'placed')
       OR NOT EXISTS (SELECT 1 FROM point_movements WHERE order_id = NEW.id) THEN
        RAISE EXCEPTION 'order % has no «placed» event or no payment', NEW.id USING ERRCODE = 'MA030';
    END IF;
    RETURN NULL;
END $$;

CREATE CONSTRAINT TRIGGER orders_complete AFTER INSERT ON orders
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION orders_check_complete();

-- Order event transitions (BP-14..BP-17, FT-19, FT-20, assumption D-9).
CREATE FUNCTION order_events_guard() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
DECLARE
    o         orders%ROWTYPE;
    v_types   order_event_type[];
    v_issued  timestamptz;
BEGIN
    IF NOT is_privileged() THEN
        NEW.occurred_at := now();
        IF NEW.user_id IS DISTINCT FROM app_user_id() THEN
            RAISE EXCEPTION 'event author must be the current user' USING ERRCODE = 'MA031';
        END IF;
    END IF;

    -- Serialise all events of one order (e.g. «cancel» vs «issue» race).
    SELECT * INTO o FROM orders WHERE id = NEW.order_id FOR UPDATE;
    SELECT coalesce(array_agg(event_type), '{}'),
           max(occurred_at) FILTER (WHERE event_type = 'issued')
      INTO v_types, v_issued
      FROM order_events WHERE order_id = NEW.order_id;

    CASE NEW.event_type
    WHEN 'placed' THEN
        IF cardinality(v_types) > 0 THEN
            RAISE EXCEPTION 'order already placed' USING ERRCODE = 'MA032';
        END IF;
        IF NEW.user_id <> o.student_id THEN
            RAISE EXCEPTION 'only the student places his order' USING ERRCODE = 'MA033';
        END IF;
    WHEN 'issued' THEN
        IF NOT 'placed' = ANY (v_types) OR 'cancelled' = ANY (v_types) OR 'issued' = ANY (v_types) THEN
            RAISE EXCEPTION 'order cannot be issued in its current state' USING ERRCODE = 'MA032';
        END IF;
    WHEN 'cancelled' THEN
        IF NOT 'placed' = ANY (v_types) OR 'issued' = ANY (v_types) OR 'cancelled' = ANY (v_types) THEN
            RAISE EXCEPTION 'only a placed, not issued order can be cancelled' USING ERRCODE = 'MA032';
        END IF;
        IF NEW.user_id <> o.student_id THEN
            RAISE EXCEPTION 'only the student cancels his order' USING ERRCODE = 'MA033';
        END IF;
    WHEN 'returned' THEN
        IF NOT 'issued' = ANY (v_types) OR 'returned' = ANY (v_types) THEN
            RAISE EXCEPTION 'only an issued order can be returned' USING ERRCODE = 'MA032';
        END IF;
        IF NEW.occurred_at > v_issued + make_interval(days => param_int('return_days')) THEN
            RAISE EXCEPTION 'return period of % days has expired', param_int('return_days')
                USING ERRCODE = 'MA034';
        END IF;
    END CASE;

    IF NEW.event_type IN ('issued', 'returned') THEN
        IF NOT has_role(NEW.user_id, 'shop') THEN
            RAISE EXCEPTION 'only a shop employee issues and accepts returns' USING ERRCODE = 'MA035';
        END IF;
        IF NEW.user_id = o.student_id THEN
            RAISE EXCEPTION 'a shop employee cannot serve his own order' USING ERRCODE = 'MA036';
        END IF;
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER order_events_guard BEFORE INSERT ON order_events
    FOR EACH ROW EXECUTE FUNCTION order_events_guard();

-- Cancel and return: payment cancelled (points back) and stock +1 in the same
-- transaction (BP-17). Lock order: balance, then product, as in purchase().
CREATE FUNCTION order_events_refund() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
BEGIN
    IF NEW.event_type IN ('cancelled', 'returned') THEN
        UPDATE point_movements SET cancelled_at = NEW.occurred_at WHERE order_id = NEW.order_id;
        UPDATE products SET stock = stock + 1
         WHERE id = (SELECT product_id FROM orders WHERE id = NEW.order_id);
    END IF;
    RETURN NULL;
END $$;

CREATE TRIGGER order_events_refund AFTER INSERT ON order_events
    FOR EACH ROW EXECUTE FUNCTION order_events_refund();

-- Purchase (FT-18) as one stored function: one round trip, one transaction,
-- fixed lock order balance -> product. The code is generated by the server;
-- on unique violation of orders_pickup_code_key the server retries with a new one.
-- p_request is the client's idempotency key: a repeated call after a lost
-- response returns the existing order and changes nothing (TS-4).
CREATE FUNCTION purchase(p_student bigint, p_product integer, p_code text, p_request uuid) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
DECLARE
    v_balance integer;
    p         products%ROWTYPE;
    v_order   bigint;
BEGIN
    IF NOT is_privileged() AND p_student IS DISTINCT FROM app_user_id() THEN
        RAISE EXCEPTION 'a student buys only for himself' USING ERRCODE = 'MA040';
    END IF;
    SELECT value INTO v_balance FROM balances WHERE student_id = p_student FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'only a student can buy' USING ERRCODE = 'MA041';
    END IF;
    -- Checked under the balance lock, so two concurrent repeats see each other.
    SELECT id INTO v_order FROM orders WHERE request_id = p_request;
    IF FOUND THEN
        IF (SELECT student_id FROM orders WHERE id = v_order) <> p_student THEN
            RAISE EXCEPTION 'request id belongs to another student' USING ERRCODE = 'MA045';
        END IF;
        RETURN v_order;
    END IF;
    SELECT * INTO p FROM products WHERE id = p_product FOR UPDATE;
    IF NOT FOUND OR NOT p.on_sale THEN
        RAISE EXCEPTION 'product is not on sale' USING ERRCODE = 'MA042';
    END IF;
    IF p.stock = 0 THEN
        RAISE EXCEPTION 'product is out of stock' USING ERRCODE = 'MA043';
    END IF;
    IF v_balance < p.price THEN
        RAISE EXCEPTION 'not enough points' USING ERRCODE = 'MA044',
            DETAIL = format('missing=%s', p.price - v_balance);
    END IF;

    INSERT INTO orders (pickup_code, purchase_price, student_id, product_id, request_id)
    VALUES (upper(p_code), p.price, p_student, p_product, p_request)
    RETURNING id INTO v_order;
    INSERT INTO order_events (order_id, event_type, user_id) VALUES (v_order, 'placed', p_student);
    INSERT INTO point_movements (amount, order_id) VALUES (-p.price, v_order);
    UPDATE products SET stock = stock - 1 WHERE id = p_product;
    RETURN v_order;
END $$;

CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON products
    FOR EACH ROW EXECUTE FUNCTION audit_row('id');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON orders
    FOR EACH ROW EXECUTE FUNCTION audit_row('id');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON order_events
    FOR EACH ROW EXECUTE FUNCTION audit_row('id');
