CREATE TABLE IF NOT EXISTS eventos (
    id SERIAL PRIMARY KEY,
    ts TIMESTAMP NOT NULL,
    garita VARCHAR(50),
    zona VARCHAR(10),
    movimiento VARCHAR(20),
    placa VARCHAR(20)
);