package app.popcornsociety.identity.api;

import java.time.Instant;

public record PasskeyCredentialResponse(
    String credentialId, String label, Instant createdAt, Instant lastUsedAt) {}
