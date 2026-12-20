-- MagliasinaNG leaderboards (Cloudflare D1). A player is a random id made by the launcher, with a nickname and the
-- hash of a random key only that launcher knows (no account, no e-mail).
CREATE TABLE players (
  id TEXT PRIMARY KEY,
  key_hash TEXT NOT NULL,
  nickname TEXT NOT NULL UNIQUE COLLATE NOCASE,
  created_at TEXT NOT NULL,
  banned INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE runs (
  player_id TEXT NOT NULL REFERENCES players(id),
  id TEXT NOT NULL,                 -- the run's id from the game's file (unique per player)
  route TEXT NOT NULL,
  dir TEXT NOT NULL,                -- fwd | rev
  time_ms INTEGER NOT NULL,         -- race time + recoveries x penalty, as the mission shows it
  recoveries INTEGER NOT NULL,
  splits TEXT NOT NULL,             -- JSON list of ms
  model TEXT NOT NULL,
  config TEXT NOT NULL,
  vehicle_name TEXT NOT NULL,
  class TEXT NOT NULL,              -- the game's performance class D C B A S X
  pi REAL,
  game TEXT,
  map TEXT,
  driven_at TEXT NOT NULL,
  received_at TEXT NOT NULL,
  ip_hash TEXT NOT NULL,            -- SHA-256 of the IP and a secret salt, for the rate limit only
  hidden INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (player_id, id)
);

CREATE INDEX runs_board ON runs (route, dir, hidden, time_ms);
CREATE INDEX runs_ip ON runs (ip_hash, received_at);
