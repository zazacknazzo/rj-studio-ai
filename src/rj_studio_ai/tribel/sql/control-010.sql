-- Until the terminal cut the imported company is either hidden or read-only.
CREATE VIEW pending_imports AS
SELECT tenant FROM origin_imports
EXCEPT SELECT tenant FROM transition_events WHERE state='released';
