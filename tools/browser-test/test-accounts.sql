-- The two test characters of tools/browser-test, for the LOCAL test database
-- only (setup.sh refuses any host but 127.0.0.1/localhost). Idempotent: an
-- account or character that already exists is left as it is.
--   bot41@test.com / bot12345 -> "Bot 41a"   (the character shot.js plays)
--   bot42@test.com / bot12345 -> "Bot 42a"   (the buddy, a protocol bot)
-- Level 50 knights at 822,1335,7 (the temple the QA bots use); the names
-- follow tools/qa/bot.py's "Bot NNa" scheme, which /qaeval requires. A
-- lastlogin is set so the server skips the new-character greeting (the
-- outfit window and the starter kit would cover the screen).
INSERT INTO accounts (name, password, email, type, creation)
  SELECT 'bot41', SHA1('bot12345'), 'bot41@test.com', 1, UNIX_TIMESTAMP() FROM DUAL
  WHERE NOT EXISTS (SELECT 1 FROM accounts WHERE email = 'bot41@test.com' OR name = 'bot41');
INSERT INTO accounts (name, password, email, type, creation)
  SELECT 'bot42', SHA1('bot12345'), 'bot42@test.com', 1, UNIX_TIMESTAMP() FROM DUAL
  WHERE NOT EXISTS (SELECT 1 FROM accounts WHERE email = 'bot42@test.com' OR name = 'bot42');
INSERT INTO players (name, account_id, group_id, level, vocation, health, healthmax, experience,
                     mana, manamax, cap, sex, soul, looktype, lookhead, lookbody, looklegs, lookfeet,
                     town_id, posx, posy, posz, lastlogin, conditions)
  SELECT 'Bot 41a', a.id, 1, 50, 4, 600, 600, 1847300, 90, 90, 470, 1, 0, 128, 95, 113, 39, 115, 8, 822, 1335, 7, UNIX_TIMESTAMP(), ''
  FROM accounts a WHERE a.email = 'bot41@test.com'
  AND NOT EXISTS (SELECT 1 FROM players WHERE name = 'Bot 41a');
INSERT INTO players (name, account_id, group_id, level, vocation, health, healthmax, experience,
                     mana, manamax, cap, sex, soul, looktype, lookhead, lookbody, looklegs, lookfeet,
                     town_id, posx, posy, posz, lastlogin, conditions)
  SELECT 'Bot 42a', a.id, 1, 50, 4, 600, 600, 1847300, 90, 90, 470, 1, 0, 129, 95, 113, 39, 115, 8, 823, 1335, 7, UNIX_TIMESTAMP(), ''
  FROM accounts a WHERE a.email = 'bot42@test.com'
  AND NOT EXISTS (SELECT 1 FROM players WHERE name = 'Bot 42a');
SELECT p.name, a.email, p.posx, p.posy, p.posz FROM players p JOIN accounts a ON a.id = p.account_id
  WHERE p.name IN ('Bot 41a', 'Bot 42a');
