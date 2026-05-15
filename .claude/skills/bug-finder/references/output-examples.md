# Output Examples

Complete examples of correct bug-finder output for different scenarios.
Use these as templates for structure and level of detail.

---

## Example 1: Solo — Simple Function Bug

**User prompt:** "Why does my formatDate() function return 'Invalid Date' for Unix timestamps?"

### Expected output:

---

**Investigation approach:**

1. Extracted symptom: `formatDate()` returns "Invalid Date" for Unix timestamps (millisecond values)
2. GitNexus freshness: `READ gitnexus://repo/my-app/context` — index is current
3. Symbol query: `gitnexus_query({query: "formatDate Invalid Date Unix timestamp milliseconds"})` — found `formatDate` in `src/utils/dates.js`
4. Context trace: `gitnexus_context({name: "formatDate"})` — called by 12 components, no callees

**Scope decision:** Continuing solo — scope is a single utility function in `src/utils/dates.js`, no external dependencies, root cause is visible from the implementation pattern.

## Root cause

`formatDate()` in `src/utils/dates.js` passes its input directly to `new Date(value)` without coercing numeric timestamps to `Number` type. When the timestamp arrives as a string (e.g., from a JSON response or query parameter), `new Date("1609459200000")` interprets it as an invalid date string rather than a millisecond timestamp.

## Why users see this

1. Unix timestamp is stored/transmitted as a string (e.g., `"1609459200000"`)
2. `formatDate(timestamp)` receives the string value
3. `new Date("1609459200000")` → JavaScript tries to parse as date string → fails
4. Returns `"Invalid Date"` string to the caller
5. UI displays "Invalid Date" to the user

## Suspect location

File: `src/utils/dates.js`
Function: `formatDate`
Line: 3 (the `new Date(value)` call)

## Recommended fix

Coerce the input to a number before constructing the Date:

```javascript
function formatDate(value) {
  const timestamp = typeof value === 'string' ? Number(value) : value;
  const date = new Date(timestamp);
  if (isNaN(date.getTime())) {
    throw new Error(`Invalid date input: ${value}`);
  }
  return date.toLocaleDateString();
}
```

---

## Example 2: Solo — Deploy-Correlated 500 Error

**User prompt:** "Something is broken in prod. Users are getting a 500 error when they try to check out. It started happening after yesterday's deploy."

### Expected output:

---

**Investigation approach:**

1. Extracted symptom: 500 on checkout, started after yesterday's deploy (regression)
2. GitNexus freshness: `READ gitnexus://repo/ecommerce/context` — index includes yesterday's commit
3. Symbol query: `gitnexus_query({query: "checkout 500 POST payment order handler"})` — found `CheckoutController.processOrder()` and `PaymentService.charge()`
4. Context trace:
   - `gitnexus_context({name: "processOrder"})` — calls `validateCart`, `createOrder`, `chargePayment`
   - `gitnexus_context({name: "chargePayment"})` — calls `PaymentGateway.createIntent()`
5. Execution flow: `READ gitnexus://repo/ecommerce/process/checkout`

**Scope decision:** Continuing solo — suspects are confined to `CheckoutController` and `PaymentService` (2 modules), call chain is 3 hops deep, and yesterday's diff shows `PaymentGateway.createIntent()` signature changed.

## Root cause

`PaymentService.chargePayment()` in `src/services/payment.service.ts` calls `PaymentGateway.createIntent(amount, currency)` but yesterday's deploy refactored `createIntent` to accept a single options object `createIntent({amount, currency, metadata})`. The positional arguments are now interpreted as the options object, causing a TypeError when the gateway tries to read `options.amount`.

## Why users see this

1. User clicks "Place Order" → `CheckoutController.processOrder()` is invoked
2. `processOrder()` calls `PaymentService.chargePayment(cart.total, 'USD')`
3. `chargePayment()` calls `PaymentGateway.createIntent(amount, currency)` — old signature
4. `createIntent` now expects `({amount, currency, metadata})` — receives `(1299, 'USD')` as positional args
5. `options.amount` is `undefined` → gateway SDK throws → unhandled exception → 500

## Suspect location

File: `src/services/payment.service.ts`
Function: `chargePayment`
Line: 47 (the `createIntent(amount, currency)` call)

## Recommended fix

Update the call site to match the new API signature:

```typescript
// Before (broken):
const intent = await this.gateway.createIntent(amount, currency);

// After (fixed):
const intent = await this.gateway.createIntent({ amount, currency, metadata: { orderId } });
```

---

## Example 3: Escalate — Multi-Service Outage

**User prompt:** "Multiple services are failing simultaneously. Payment service returns 503, notification service is timing out, and user service shows connection refused. Started at 3 AM when our auto-scaling kicked in."

### Expected output:

---

**Investigation approach:**

1. Extracted symptom: 3 services failing (payment 503, notification timeout, user connection refused), correlated with 3 AM auto-scaling event
2. GitNexus freshness: `READ gitnexus://repo/platform/context` — index current
3. Symbol queries:
   - `gitnexus_query({query: "payment service 503 connection pool scaling"})` → `DatabasePool` in `shared/infra/db.ts`
   - `gitnexus_query({query: "notification timeout connection startup initialization"})` → `NotificationService.init()` 
   - `gitnexus_query({query: "user service connection refused scaling pool"})` → `UserDbClient` in `user-service/src/db.ts`
4. Cross-reference: all 3 services import from `shared/infra/db.ts` → shared `DatabasePool` class

**Scope decision:** Escalating to squad — criterion 1 (suspects span 3+ services: payment, notification, user) AND criterion 3 (data transformation across shared infra → individual service layers) triggered. The scaling event creates a cross-cutting failure that requires parallel investigation.

### Squad deployment

Created squad `bug1` with:
- `bug1-Orchestrator` — coordinates investigation
- `bug1-Planner` — maps affected services via GitNexus
- `bug1-CodeTracer` — traces DatabasePool initialization in each service
- `bug1-DatabaseSpecialist` — analyzes connection pool config and scaling behavior
- `bug1-CodeReviewer` — validates findings

Task brief written to `/memories/session/bug1-task-brief.md`.

## Root cause

`DatabasePool` in `shared/infra/db.ts` creates a fixed-size connection pool at service startup (line 23: `maxConnections: 10`). When auto-scaling launches new instances simultaneously at 3 AM, all new instances attempt to establish 10 connections each, exceeding the database's `max_connections` limit (default: 100). The DB rejects new connections → services get `ECONNREFUSED` or timeout → cascading 503s.

## Why users see this

1. Auto-scaler triggers at 3 AM → launches N new service instances simultaneously
2. Each instance calls `DatabasePool.initialize()` → opens 10 connections
3. N × 10 connections exceed DB `max_connections` (100)
4. DB rejects additional connections → `ECONNREFUSED`
5. Payment service: pool exhausted → 503
6. Notification service: connection attempt hangs → timeout
7. User service: immediate rejection → connection refused

## Suspect location

File: `shared/infra/db.ts`
Function: `DatabasePool.initialize()`
Line: 23 (pool size config) and line 45 (no connection retry/backoff)

## Recommended fix

1. Add exponential backoff to connection initialization:

```typescript
async initialize(): Promise<void> {
  const maxRetries = 5;
  for (let i = 0; i < maxRetries; i++) {
    try {
      await this.pool.connect();
      return;
    } catch (err) {
      if (i === maxRetries - 1) throw err;
      await sleep(Math.pow(2, i) * 1000 + Math.random() * 500);
    }
  }
}
```

2. Use dynamic pool sizing based on available connections:

```typescript
const maxConnections = Math.min(10, Math.floor(DB_MAX_CONNECTIONS / EXPECTED_INSTANCES));
```

3. Stagger scaling events (infrastructure-level fix):
   - Configure auto-scaler to add instances gradually (1 per 30s) instead of all at once

---

## Example 4: Degraded Mode (GitNexus unavailable)

**User prompt:** "Our health check endpoint works perfectly in local dev and staging, but starts failing exactly 2 minutes after deployment to production."

### Expected output:

---

**Investigation approach:**

1. Extracted symptom: Health check passes locally/staging, fails in prod after exactly 2 minutes post-deploy
2. GitNexus freshness: Attempted `READ gitnexus://repo/service/context` — GitNexus MCP tools unavailable in this environment
3. **Intended GitNexus queries** (would execute if available):
   - `gitnexus_query({query: "health check endpoint startup timeout connection idle"})` — to find health check handler and its dependencies
   - `gitnexus_context({name: "healthCheck"})` — to trace what the health check actually verifies
   - `READ gitnexus://repo/service/process/healthCheck` — to see the full execution flow
4. Fell back to symptom-pattern analysis

**Scope decision:** Continuing solo — the 2-minute timing is a strong diagnostic signal pointing to a single failure mechanism (connection idle timeout). Scope is likely confined to the health check handler and its dependency connections.

## Root cause

Hypothesis: The health check endpoint verifies connectivity to a downstream dependency (database, Redis, or external service) using a persistent connection. In production, a network-layer idle timeout (load balancer, NAT gateway, or the dependency server) silently terminates TCP connections after ~120 seconds of inactivity. The health check's connection pool holds a now-dead connection and returns it for the health check → the check fails with a connection error.

This doesn't reproduce locally because:
- Local: no intermediate network layer with idle timeouts
- Staging: likely has different timeout settings or more frequent traffic keeping connections warm

## Why users see this

1. Service deploys → establishes fresh connections to dependencies
2. Health check passes immediately (connections are alive)
3. ~2 minutes pass with no traffic on that specific connection
4. Network layer (ALB/NAT/firewall) kills idle TCP connection silently
5. Health check attempts to use the now-dead connection
6. Connection error → health check returns 503 → orchestrator marks instance unhealthy

## Suspect location

File: Likely `src/health/health.controller.ts` or `src/health/health.service.ts`
Function: The health check handler that verifies downstream connectivity
Line: The connection reuse call (e.g., `pool.query('SELECT 1')` or `redis.ping()`)

## Recommended fix

Configure connection pool to discard idle connections before the network timeout:

```typescript
// Database pool config
const pool = new Pool({
  // ... other config
  idleTimeoutMillis: 60000,  // Discard connections idle > 60s (below network's 120s)
  connectionTimeoutMillis: 5000,
  keepAlive: true,
  keepAliveInitialDelayMillis: 30000,
});
```

Or add connection validation before use:

```typescript
async healthCheck(): Promise<HealthStatus> {
  try {
    // Use a fresh connection or validate existing one
    const client = await pool.connect();
    try {
      await client.query('SELECT 1');
      return { status: 'healthy' };
    } finally {
      client.release(true); // true = destroy connection, don't return to pool
    }
  } catch (err) {
    return { status: 'unhealthy', error: err.message };
  }
}
```
