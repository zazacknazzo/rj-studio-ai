"""Application access for the V7 tables and cold verification on PostgreSQL 17."""

from psycopg import sql

from .archive_data import check
from .storage import CONTROL

READ_ONLY = {
    CONTROL: {"tribel_schema", "origin_imports", "transition_events", "model_costs"},
    "company": {
        "tribel_schema",
        "inherited_calendar",
        "inherited_revocations",
        "inherited_receipts",
        "origin_proof",
    },
}
APPEND_ONLY = {
    CONTROL: {
        "admin_events",
        "platform_receipts",
        "reconciliations",
        "commercial_history",
        "model_reservations",
        "model_results",
        "model_adjustments",
        "channel_audit",
    },
    "company": {
        "company_events",
        "case_proposals",
        "case_decisions",
        "operation_receipts",
        "whatsapp_events",
        "whatsapp_receipts",
        "whatsapp_aliases",
        "whatsapp_resolutions",
        "whatsapp_accounts",
        "whatsapp_checks",
    },
}

# Existing pilot restrictions are applied by cluster.provision_db before the callback.
IMMUTABLE = {"livia_schema", "alembic_version", "livia_import"}


def restrict(db, role, kind):
    """Same transaction as the initial grants or database migration."""
    for verb, tables in (
        ("INSERT, UPDATE, DELETE", READ_ONLY[kind]),
        ("UPDATE, DELETE", APPEND_ONLY[kind]),
    ):
        db.execute(
            sql.SQL("REVOKE {} ON {} FROM {}").format(
                sql.SQL(verb), sql.SQL(",").join(sql.Identifier(t) for t in sorted(tables)), role
            )
        )


def databases(owner, names):
    """Only the cluster owner and the matching application role may enter each protected DB."""
    check(
        not owner.execute(
            """SELECT 1 FROM pg_roles r CROSS JOIN pg_database d
             WHERE r.rolname<>'postgres' AND d.datname=ANY(%s)
             AND (has_database_privilege(r.oid,d.oid,'CONNECT')
                   IS DISTINCT FROM (r.rolname=d.datname)
                 OR has_database_privilege(r.oid,d.oid,'TEMP,CREATE,CONNECT WITH GRANT OPTION')
                 OR d.datdba<>'postgres'::regrole)
             LIMIT 1""",
            (sorted(names),),
        ).fetchone()
    )


def verify(db, kind):
    """Check actual privileges, including inherited, public and column-level grants."""
    # Reject dormant grants as well. A future CONNECT must not revive them.
    check(
        not db.execute("""SELECT 1 FROM pg_class c CROSS JOIN LATERAL aclexplode(c.relacl) a
        WHERE c.relnamespace='public'::regnamespace AND c.relkind IN ('r','p','v','f','m','S')
        AND a.grantee NOT IN ('postgres'::regrole,current_database()::regrole)
        LIMIT 1""").fetchone()
    )
    immutable = sorted(READ_ONLY[kind] | IMMUTABLE)
    append = sorted(APPEND_ONLY[kind] | {"publications"})
    check(
        db.execute("""SELECT has_schema_privilege(oid,'public','USAGE')
                 AND NOT has_schema_privilege(oid,'public','CREATE,USAGE WITH GRANT OPTION')
                 AND NOT (rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole
                          OR rolreplication)
                 AND NOT EXISTS (SELECT FROM pg_auth_members m WHERE m.member=r.oid)
                 AND NOT has_database_privilege(oid,current_database(),
                         'TEMP,CREATE,CONNECT WITH GRANT OPTION')
                 AND has_database_privilege(oid,current_database(),'CONNECT')
             FROM pg_roles r WHERE rolname=current_database()""").fetchone()
        == (True,)
    )
    check(
        not db.execute(
            """WITH relations AS (
                SELECT c.oid, c.relkind,c.relowner,c.relname,r.oid AS app,
                       c.relname=ANY(%s) AS fixed, c.relname=ANY(%s) AS log
                FROM pg_class c CROSS JOIN pg_roles r WHERE c.relnamespace='public'::regnamespace
                AND r.rolname=current_database() AND c.relkind IN ('r','p','v','f','m','S')
             )
             SELECT 1 FROM relations WHERE relowner<>'postgres'::regrole OR CASE
             WHEN relkind='S' THEN
                 NOT has_sequence_privilege(app,oid,'SELECT')
                 OR NOT has_sequence_privilege(app,oid,'USAGE')
                 OR has_sequence_privilege(app,oid,
                        'UPDATE,USAGE WITH GRANT OPTION,SELECT WITH GRANT OPTION')
             ELSE
                 NOT has_table_privilege(app,oid,'SELECT')
                 OR has_table_privilege(app,oid,'TRIGGER,TRUNCATE,REFERENCES,MAINTAIN')
                 OR has_table_privilege(app,oid,'SELECT WITH GRANT OPTION,UPDATE WITH GRANT OPTION')
                 OR has_table_privilege(app,oid,'INSERT WITH GRANT OPTION,DELETE WITH GRANT OPTION')
                 OR has_any_column_privilege(app,oid,'REFERENCES')
                 OR has_table_privilege(app,oid,'INSERT')=fixed
                 OR (fixed AND has_any_column_privilege(app,oid,'INSERT'))
                 OR has_table_privilege(app,oid,'UPDATE')=(fixed OR log)
                 OR ((fixed OR log) AND has_any_column_privilege(app,oid,'UPDATE'))
                 OR has_table_privilege(app,oid,'DELETE')=(fixed OR log)
                 OR EXISTS (SELECT FROM pg_attribute a
                         WHERE a.attrelid=relations.oid AND a.attacl IS NOT NULL)
             END LIMIT 1""",
            (immutable, append),
        ).fetchone()
    )
