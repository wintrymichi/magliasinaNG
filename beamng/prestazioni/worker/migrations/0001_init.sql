-- One row per time the map was loaded. No address, no player, no PC id: `id` is random and used once, only so that a
-- session sent twice counts once. `day` is the day it arrived (no time of day). `data` is the checked session as JSON.
CREATE TABLE sessions (
  id    TEXT PRIMARY KEY,
  day   TEXT NOT NULL,
  level TEXT NOT NULL,
  data  TEXT NOT NULL
);
CREATE INDEX sessions_day ON sessions (day);
