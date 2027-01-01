-- Record the verified application route, never text from a customer.
-- A previous release has no trustworthy source for this classification.
ALTER TABLE whatsapp_jobs ADD COLUMN response_class text CHECK (
    response_class IS NULL OR
    (source='assistant' AND response_class IN ('information','request','decision'))
);
