-- A 013 installation could retire a verified route before persisting its
-- binding. Only use an immutable origin message in the same thread as proof.
-- Never infer a business account merely from the telephone number.
WITH anchored AS (
    SELECT DISTINCT e.thread, o.line
    FROM origin_proof o JOIN whatsapp_entries e ON e.channel=o.channel
    WHERE left(e.identity,8)='history-'
), proven AS (
    SELECT t.channel, a.line FROM anchored a JOIN whatsapp_threads t ON t.id=a.thread
    UNION SELECT e.channel, a.line FROM anchored a JOIN whatsapp_entries e ON e.thread=a.thread
)
INSERT INTO whatsapp_accounts(channel,binding)
    SELECT channel,min(line) FROM proven GROUP BY channel HAVING count(DISTINCT line)=1
ON CONFLICT DO NOTHING;
