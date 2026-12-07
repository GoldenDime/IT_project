package app

import (
	"context"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/goldendime/it_project/backend/internal/academic"
	"github.com/goldendime/it_project/backend/internal/accounts"
	"github.com/goldendime/it_project/backend/internal/shop/repository/photos"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

func initialize(ctx context.Context, c Config) error {
	if c.Dataset != "empty" && c.Dataset != "demo" {
		return fmt.Errorf("unknown BS_DATASET %q", c.Dataset)
	}
	cfg := c.Migrator.Copy()
	cfg.ConnConfig.RuntimeParams["role"] = "mai_owner"
	pool, err := pgxpool.NewWithConfig(ctx, cfg)
	if err != nil {
		return err
	}
	defer pool.Close()
	reference, err := os.ReadFile(c.Reference)
	if err != nil {
		return err
	}
	if _, err = pool.Exec(ctx, string(reference)); err != nil {
		return fmt.Errorf("reference data: %w", err)
	}
	if err = initializeDataset(ctx, pool, c); err != nil {
		return err
	}
	if c.Dataset == "demo" {
		if c.Operator == nil {
			return fmt.Errorf("demo bootstrap requires BS_OPERATOR_DSN")
		}
		op, err := pgxpool.NewWithConfig(ctx, c.Operator)
		if err != nil {
			return err
		}
		defer op.Close()
		const query = `
			INSERT INTO user_roles(user_id, role_id)
			SELECT
			    u.id,
			    r.id
			FROM users u,
			    roles r
			WHERE u.email =('admin' || '@staff.mai.demo')
			    AND u.is_active
			    AND u.consent_at IS NOT NULL
			    AND r.code = 'admin'
			ON CONFLICT
			    DO NOTHING
		`
		_, err = op.Exec(ctx, query)
		if err != nil {
			return err
		}
	}
	if c.Schedule != "" {
		data, err := os.ReadFile(setting("BS_SCHEDULE_TEMPLATE", "/app/ops/schedule-demo.json"))
		if err != nil {
			return err
		}
		loc, err := time.LoadLocation("Europe/Moscow")
		if err != nil {
			return err
		}
		data = []byte(strings.ReplaceAll(string(data), "{{today}}", time.Now().In(loc).Format("2006-01-02")))
		if err := os.MkdirAll(filepath.Dir(c.Schedule), 0750); err != nil {
			return err
		}
		if err = os.WriteFile(c.Schedule+".tmp", data, 0640); err != nil {
			return err
		}
		if err = os.Rename(c.Schedule+".tmp", c.Schedule); err != nil {
			return err
		}
		app, err := pgxpool.NewWithConfig(ctx, c.DB)
		if err != nil {
			return err
		}
		defer app.Close()
		_, err = academic.New(app).Import(ctx, c.Schedule)
		return err
	}
	return nil
}
func initializeDataset(ctx context.Context, pool *pgxpool.Pool, c Config) error {
	return pgx.BeginFunc(ctx, pool, func(tx pgx.Tx) error {
		const query = `
			SELECT
			    pg_advisory_xact_lock(hashtext('dataset_init'))
		`
		if _, err := tx.Exec(ctx, query); err != nil {
			return err
		}
		var current string
		const selectInstallationQuery = `
			SELECT dataset
			FROM installation
		`
		err := tx.QueryRow(ctx, selectInstallationQuery).Scan(&current)
		if err == nil {
			if current != c.Dataset {
				return fmt.Errorf("existing dataset %q, requested %q; choose another Compose project for a fresh demo", current, c.Dataset)
			}
			return nil
		}
		if !errors.Is(err, pgx.ErrNoRows) {
			return err
		}
		if c.Mode == "demo" || c.Mode == "test" {
			const query = `
				UPDATE parameters
				SET
				    value = 'student.mai.demo,staff.mai.demo'
				WHERE code = 'email_domains'
			`
			if _, err = tx.Exec(ctx, query); err != nil {
				return err
			}
		}
		if c.Dataset == "demo" {
			var exists bool
			const query = `
				SELECT
				    EXISTS (
				        SELECT id
				        FROM users
				        UNION ALL
				        SELECT
				            id::bigint
				        FROM products)
			`
			if err = tx.QueryRow(ctx, query).Scan(&exists); err != nil {
				return err
			}
			if exists {
				return fmt.Errorf("demo fixtures require a fresh database")
			}
			if err = demo(ctx, tx, c); err != nil {
				return err
			}
		}
		const insertInstallationQuery = `
			INSERT INTO installation(dataset)
			    VALUES ($1)
		`
		_, err = tx.Exec(ctx, insertInstallationQuery, c.Dataset)
		return err
	})
}
func demo(ctx context.Context, tx pgx.Tx, c Config) error {
	password, err := demoPassword(setting("BS_DEMO_PASSWORD_FILE", "/db-secrets/demo-password"))
	if err != nil {
		return err
	}
	fixture, err := os.ReadFile(setting("BS_DEMO_SQL", "/app/demo-fixture.sql"))
	if err != nil {
		return err
	}
	const query = `
		SELECT
		    set_config('demo.hash', 'pending individual hash', TRUE)
	`
	if _, err = tx.Exec(ctx, query); err != nil {
		return err
	}
	if _, err = tx.Exec(ctx, string(fixture)); err != nil {
		return fmt.Errorf("load demo snapshots: %w", err)
	}
	const seedDemoQuery = `
		SELECT
		    set_config('app.user_id', '', TRUE);

		UPDATE users
		SET
		    email = replace(replace(email, '@mai.education', '@student.mai.demo'), '@mai.ru', '@staff.mai.demo');

		INSERT INTO users(email, full_name, password_hash, consent_at, consent_version)
		    VALUES (('admin' || '@staff.mai.demo'), 'Demo Administrator', 'pending', now(), 'demo');

		INSERT INTO user_roles(user_id, role_id)
		SELECT
		    min(students.id),
		    roles.id
		FROM students,
		    roles
		WHERE roles.code = 'shop'
		GROUP BY roles.id;

		INSERT INTO products(name, price, stock, on_sale)
		VALUES
		    ('Campus sticker', 1, 20, TRUE),
		    ('Notebook', 4, 0, TRUE),
		    ('Last badge', 2, 1, TRUE),
		    ('Archived poster', 5, 0, FALSE),
		    ('Campus tote', 10, 3, TRUE)
	`
	if _, err = tx.Exec(ctx, seedDemoQuery); err != nil {
		return err
	}
	const listUsersQuery = `
		SELECT id
		FROM users
		ORDER BY id
	`
	rows, err := tx.Query(ctx, listUsersQuery)
	if err != nil {
		return err
	}
	ids, err := pgx.CollectRows(rows, pgx.RowTo[int64])
	if err != nil {
		return err
	}
	for _, id := range ids {
		hash, err := accounts.HashPassword(password)
		if err != nil {
			return err
		}
		const query = `
			UPDATE users
			SET
			    password_hash = $1
			WHERE id = $2
		`
		if _, err = tx.Exec(ctx, query, hash, id); err != nil {
			return err
		}
	}
	image, err := os.ReadFile(setting("BS_DEMO_PHOTO", "/app/ops/mug.png"))
	if err != nil {
		return err
	}
	store, err := photos.New(c.Photos)
	if err != nil {
		return err
	}
	key, err := store.Save(ctx, image)
	if err != nil {
		return err
	}
	const updateProductsQuery = `
		UPDATE products
		SET
		    photo_path = $1
		WHERE name = 'Demo mug'
	`
	_, err = tx.Exec(ctx, updateProductsQuery, key)
	return err
}
func demoPassword(path string) (string, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return "", fmt.Errorf("read generated demo credential: %w", err)
	}
	password := strings.TrimSpace(string(data))
	if len(password) < 32 {
		return "", errors.New("demo credential is too short")
	}
	return password, nil
}
