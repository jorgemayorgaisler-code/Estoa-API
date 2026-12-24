BEGIN;
CREATE TABLE admin_mfa_credentials (
 account_id uuid PRIMARY KEY REFERENCES account_admin_grants(account_id) ON DELETE CASCADE,
 credential_id bytea NOT NULL UNIQUE,
 public_key bytea NOT NULL,
 sign_count bigint NOT NULL CHECK (sign_count >= 0)
);
CREATE TABLE admin_mfa_enrollment (
 account_id uuid PRIMARY KEY REFERENCES account_admin_grants(account_id) ON DELETE CASCADE,
 token_hash bytea NOT NULL REFERENCES account_sessions(token_hash) ON DELETE CASCADE,
 expires_at timestamptz NOT NULL
);
CREATE TABLE admin_mfa_challenges (
 account_id uuid PRIMARY KEY REFERENCES account_admin_grants(account_id) ON DELETE CASCADE,
 token_hash bytea NOT NULL REFERENCES account_sessions(token_hash) ON DELETE CASCADE,
 purpose text NOT NULL CHECK (purpose IN ('enroll','verify')),
 challenge bytea NOT NULL,
 expires_at timestamptz NOT NULL
);
CREATE TABLE admin_mfa_sessions (
 token_hash bytea PRIMARY KEY REFERENCES account_sessions(token_hash) ON DELETE CASCADE,
 account_id uuid NOT NULL REFERENCES admin_mfa_credentials(account_id) ON DELETE CASCADE,
 expires_at timestamptz NOT NULL
);
CREATE INDEX admin_mfa_sessions_account_idx ON admin_mfa_sessions(account_id);

CREATE FUNCTION clear_admin_mfa_on_grant_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 DELETE FROM admin_mfa_credentials WHERE account_id = NEW.account_id;
 DELETE FROM admin_mfa_challenges WHERE account_id = NEW.account_id;
 DELETE FROM admin_mfa_enrollment WHERE account_id = NEW.account_id;
 RETURN NEW;
END;
$$;
CREATE TRIGGER admin_mfa_grant_changed AFTER UPDATE OF revoked_at, granted_at ON account_admin_grants
 FOR EACH ROW WHEN (OLD.revoked_at IS DISTINCT FROM NEW.revoked_at OR OLD.granted_at IS DISTINCT FROM NEW.granted_at)
 EXECUTE FUNCTION clear_admin_mfa_on_grant_change();

ALTER TABLE admin_access_audit DROP CONSTRAINT admin_access_audit_action_check;
ALTER TABLE admin_access_audit ADD CHECK(action IN ('summary_read','mfa_enrolled','mfa_verified','mfa_revoked'));
COMMIT;
