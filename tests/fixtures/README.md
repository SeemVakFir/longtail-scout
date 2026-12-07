# Test fixtures

Everything in this folder is **synthetic test data**, hand-written to mirror the
documented response shapes of the CoinGecko Onchain API and the Solana
JSON-RPC API (see docs.coingecko.com and docs.solana.com).

Fixtures exist so the parsing / screening / scoring logic can be tested
deterministically without an API key. They are **never** live results and must
never be presented as such — live output lives in `examples/` (real API/RPC
responses) and in the gitignored `data/` directory.
