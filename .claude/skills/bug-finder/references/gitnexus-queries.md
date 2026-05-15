# GitNexus Query Patterns for Bug Investigation

Use these patterns to construct effective GitNexus queries for different bug categories.
Always adapt the query text to include the ACTUAL symptom keywords from the user.

---

## Query Construction Rules

1. **Include the error or symptom text** — verbatim when possible
2. **Include the affected feature/domain** — "checkout", "auth", "notification"
3. **Include the failure mode** — "500", "null", "timeout", "stale"
4. **Keep to 3–6 keywords** — too many dilutes relevance

---

## Index Freshness Check (always first)

```
READ gitnexus://repo/{repoName}/context
```

Verify:
- `lastAnalyzed` is recent (within 24h of the reported deploy/change)
- `totalFiles` and `totalSymbols` are non-zero
- If stale: tell user to run `npx gitnexus analyze`

---

## Query Patterns by Bug Category

### HTTP/API errors (4xx, 5xx)

```
gitnexus_query({query: "<endpoint> <HTTP status> <verb> handler route"})
```

Examples:
- `gitnexus_query({query: "checkout 500 POST payment order handler"})` 
- `gitnexus_query({query: "user profile 404 GET route not found"})` 
- `gitnexus_query({query: "proposals 405 method not allowed POST route"})` 

### Null/undefined errors

```
gitnexus_query({query: "<class>.<method> null undefined <affected field>"})
```

Examples:
- `gitnexus_query({query: "OrderService calculateTotal null items discount"})` 
- `gitnexus_query({query: "UserRepository findById null undefined result"})` 

### Data corruption / incorrect values

```
gitnexus_query({query: "<entity> <field> incorrect wrong corrupt transform"})
```

Examples:
- `gitnexus_query({query: "order total price calculation batch corruption"})` 
- `gitnexus_query({query: "user balance negative transaction concurrent"})` 

### Authentication / session issues

```
gitnexus_query({query: "auth session token cookie <specific symptom>"})
```

Examples:
- `gitnexus_query({query: "auth remember-me session cookie persistent login expired"})` 
- `gitnexus_query({query: "JWT token refresh 401 unauthorized intermittent"})` 

### Cache / stale data

```
gitnexus_query({query: "<entity> cache invalidation stale update read"})
```

Examples:
- `gitnexus_query({query: "profile cache invalidation stale update display"})` 
- `gitnexus_query({query: "inventory stock cache inconsistent concurrent"})` 

### Timeout / connection issues

```
gitnexus_query({query: "<service> connection pool timeout startup idle"})
```

Examples:
- `gitnexus_query({query: "database connection pool timeout idle health check"})` 
- `gitnexus_query({query: "redis connection timeout startup initialization"})` 

### Race conditions / concurrency

```
gitnexus_query({query: "<operation> concurrent race condition async parallel"})
```

Examples:
- `gitnexus_query({query: "order status update concurrent race condition parallel"})` 
- `gitnexus_query({query: "cache invalidation race write read eventual consistency"})` 

---

## Context Tracing (after query identifies suspects)

### Trace a suspect symbol's dependencies

```
gitnexus_context({name: "<suspectSymbol>"})
```

This returns callers, callees, and the module the symbol belongs to.

### Trace an execution flow end-to-end

```
READ gitnexus://repo/{repoName}/process/{processName}
```

Process names are usually the high-level user action:
- `checkout`, `login`, `createOrder`, `updateProfile`, `processPayment`

### Deep graph traversal (complex call chains)

```
gitnexus_cypher({query: "MATCH path = (a)-[*..5]->(b) WHERE a.name = '<startSymbol>' RETURN path"})
```

Use when:
- The call chain is deeper than 3 hops
- You need to find ALL paths between two symbols
- You suspect indirect dependencies

---

## Combining Signals

For complex bugs, run 2–3 queries with different angles:

1. **By symptom**: `gitnexus_query({query: "500 error checkout payment"})`
2. **By timing**: `gitnexus_query({query: "deploy migration schema change order"})`
3. **By architecture**: `gitnexus_query({query: "checkout service dependency call chain"})`

Cross-reference the results to find the intersection — symbols that appear in multiple
query results are the highest-probability suspects.
