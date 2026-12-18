-- Etimokart veritabanı şeması (SQLite). Sunucu ilk açılışta bunu KENDİSİ oluşturur;
-- bu dosya sadece inceleme/yedek içindir.  Elle kurmak istersen: sqlite3 etimokart.db < schema.sql
-- (Python ve C# sunucuları AYNI şemayı kullanır; veritabanı dosyası ikisinde de çalışır, yalnızca şifre özetleri farklıdır.)
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT NOT NULL,
  username_lc TEXT NOT NULL UNIQUE,
  pw_hash TEXT NOT NULL,
  created REAL NOT NULL,
  last_seen REAL NOT NULL DEFAULT 0,
  total_score INTEGER NOT NULL DEFAULT 0,
  best_score INTEGER NOT NULL DEFAULT 0,
  gold INTEGER NOT NULL DEFAULT 50,
  wins INTEGER NOT NULL DEFAULT 0,
  losses INTEGER NOT NULL DEFAULT 0,
  draws INTEGER NOT NULL DEFAULT 0,
  owned TEXT NOT NULL,
  active TEXT NOT NULL,
  banned INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS users_score_idx ON users(total_score DESC);
CREATE TABLE IF NOT EXISTS sessions(
  token_hash TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created REAL NOT NULL,
  expires REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS games(
  id TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  level TEXT NOT NULL,
  lives_enabled INTEGER NOT NULL,
  lives INTEGER NOT NULL,
  score INTEGER NOT NULL DEFAULT 0,
  gold INTEGER NOT NULL DEFAULT 0,
  correct INTEGER NOT NULL DEFAULT 0,
  wrong INTEGER NOT NULL DEFAULT 0,
  pool TEXT NOT NULL,
  cur INTEGER NOT NULL,
  hint_used INTEGER NOT NULL DEFAULT 0,
  issued REAL NOT NULL,
  last_action REAL NOT NULL,
  status TEXT NOT NULL DEFAULT 'active',
  summary TEXT,
  gain INTEGER NOT NULL DEFAULT 0,
  finished_at REAL NOT NULL DEFAULT 0,
  streak INTEGER NOT NULL DEFAULT 0,
  best_streak INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS games_user_idx ON games(user_id, status);
CREATE TABLE IF NOT EXISTS friendships(
  a INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  b INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  requester INTEGER NOT NULL,
  status TEXT NOT NULL,
  created REAL NOT NULL,
  PRIMARY KEY(a, b),
  CHECK(a < b)
);
CREATE TABLE IF NOT EXISTS duels(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  a_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  b_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  level TEXT NOT NULL,
  status TEXT NOT NULL,
  created REAL NOT NULL,
  words TEXT NOT NULL,
  round INTEGER NOT NULL DEFAULT 0,
  round_started REAL NOT NULL DEFAULT 0,
  round_ended REAL,
  score_a INTEGER NOT NULL DEFAULT 0,
  score_b INTEGER NOT NULL DEFAULT 0,
  seen_a REAL NOT NULL DEFAULT 0,
  seen_b REAL NOT NULL DEFAULT 0,
  lock_a REAL NOT NULL DEFAULT 0,
  lock_b REAL NOT NULL DEFAULT 0,
  log TEXT NOT NULL DEFAULT '[]',
  winner INTEGER,
  finished REAL,
  reward_a INTEGER NOT NULL DEFAULT 0,
  reward_b INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS user_stats(
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  correct_total INTEGER NOT NULL DEFAULT 0, wrong_total INTEGER NOT NULL DEFAULT 0, games_total INTEGER NOT NULL DEFAULT 0,
  correct_kolay INTEGER NOT NULL DEFAULT 0, correct_orta INTEGER NOT NULL DEFAULT 0, correct_zor INTEGER NOT NULL DEFAULT 0,
  perfect_games INTEGER NOT NULL DEFAULT 0, best_correct_streak INTEGER NOT NULL DEFAULT 0,
  win_streak INTEGER NOT NULL DEFAULT 0, best_win_streak INTEGER NOT NULL DEFAULT 0,
  login_streak INTEGER NOT NULL DEFAULT 0, best_login_streak INTEGER NOT NULL DEFAULT 0, last_claim_day TEXT NOT NULL DEFAULT '',
  purchases INTEGER NOT NULL DEFAULT 0, best_pass_tier INTEGER NOT NULL DEFAULT 0, month_wins INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS pass_state(
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  season TEXT NOT NULL, jeton INTEGER NOT NULL DEFAULT 0, premium INTEGER NOT NULL DEFAULT 0,
  claimed_free TEXT NOT NULL DEFAULT '[]', claimed_premium TEXT NOT NULL DEFAULT '[]',
  day TEXT NOT NULL DEFAULT '', day_jeton INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS achievements(
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  key TEXT NOT NULL, claimed REAL NOT NULL,
  PRIMARY KEY(user_id, key)
);
CREATE TABLE IF NOT EXISTS season_scores(
  season TEXT NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  score INTEGER NOT NULL DEFAULT 0, updated REAL NOT NULL DEFAULT 0,
  PRIMARY KEY(season, user_id)
);
CREATE TABLE IF NOT EXISTS season_winners(
  season TEXT PRIMARY KEY, user_id INTEGER, username TEXT NOT NULL DEFAULT '', score INTEGER NOT NULL DEFAULT 0,
  gold INTEGER NOT NULL DEFAULT 0, paid REAL NOT NULL DEFAULT 0
);
