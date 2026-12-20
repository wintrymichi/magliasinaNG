-- A driver the admin has verified (michi himself) may use the reserved names (wintrymichi, magliasina, ...).
ALTER TABLE players ADD COLUMN verified INTEGER NOT NULL DEFAULT 0;
