-- Snapshot of the primary production read, with PostgreSQL positional parameters.
SELECT id, name, description, photo_path, price, stock, on_sale
FROM products
WHERE NOT $1::boolean OR on_sale
ORDER BY id
LIMIT $3
OFFSET $2
