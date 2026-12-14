CREATE TABLE IF NOT EXISTS banners (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    product_name TEXT NOT NULL CHECK (length(trim(product_name)) > 0),
    price_kopecks INTEGER NOT NULL CHECK (
        typeof(price_kopecks) = 'integer' AND price_kopecks >= 0
    ),
    discount_percent INTEGER CHECK (
        discount_percent IS NULL
        OR (typeof(discount_percent) = 'integer' AND discount_percent BETWEEN 1 AND 100)
    ),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (typeof(is_active) = 'integer' AND is_active IN (0, 1))
);
