# Technical Decisions

Why the Mobile Shop MCP Assistant is built the way it is. Each entry says what was decided, why, and what was left out.

## 1. Python and the official MCP SDK, no web framework

**Decision:** The server uses the official Python `mcp` SDK and runs over stdio. There is no FastAPI and no front end.

**Why:** In MCP the "front end" is the AI app that connects to the server (the MCP Inspector, Gemini CLI, Claude Desktop). A web framework would add a layer that does not help the five features and would be one more thing to explain and secure.

## 2. Two layers: `inventory.py` and `server.py`

**Decision:** All shop logic lives in `inventory.py` as plain Python functions. `server.py` only describes the tools and turns errors into messages.

**Why:** The logic can be tested without MCP (43 tests), and the server can be tested separately (6 tests). When something breaks, the layer to look at is clear. The same functions also power a small command-line tool, which made manual checking possible before any AI app was connected.

## 3. JSON files, not a database

**Decision:** Products and sales are two JSON files.

**Why:** At 30 products and 70 sales a database adds setup without adding value, and JSON can be read by anyone reviewing the project. Because only `inventory.py` reads the files, moving to SQLite later changes one file.

## 4. SKU as the identity of a product

**Decision:** Every product has a unique SKU such as `CBL-USBC-1M`, and tools that act on one product take the SKU.

**Why:** Names are not unique enough: Type-C Cable 1m, Type-C Cable 2m and Samsung Original Type-C Cable are all "Type-C cables". A list position would shift when items are added or removed. A SKU never changes. SKU input is trimmed and case-insensitive, so `cvr-vivo-y20` works.

## 5. Business rules written down

- **Low stock means at or below the reorder level.** An owner wants to reorder when the shelf reaches the level, not after it passes it. `shortage = reorder_level - stock`. Out-of-stock items are listed first, then the biggest shortage.
- **The sales period ends on the latest sale in the data, not on today's date.** This makes demos and tests give the same answer every time. A live system would use the current date.
- **Each sale stores its own `unit_price`.** Prices change, and old sales must keep the price actually charged.
- **Search needs every word to match.** "vivo y20 glass" returns one product, not everything Vivo.

## 6. Read-only tools

**Decision:** All five tools only read data, and each is marked `readOnlyHint` so an AI app can treat them as safe.

**Why:** The brief asks for inventory and sales information, not changes. A read-only server has a much smaller risk: a confused or manipulated AI cannot damage the shop's records. A test confirms the data files are byte-for-byte unchanged after every function runs. Adding write tools would need confirmation steps and an audit trail, so it is listed as future work rather than done halfway.

## 7. Tool descriptions are part of the design

**Decision:** Tool names are verbs (`check_stock`, `list_low_stock`), and each description says what the tool returns and when to use it. Parameters carry their own short descriptions and examples.

**Why:** The AI chooses a tool by reading these descriptions, so they work like a menu. The `sku` parameter points to `search_products` for finding the right value, which lets the AI recover on its own.

## 8. Error handling

**Decision:**

- Expected problems raise one error type, `ShopError`, with a message written for the user. The server passes these through as tool errors.
- Unexpected errors are **not** passed to the AI, because they could expose file paths or internals.
- A search with no matches returns an empty list (not an error). An unknown SKU is an error, because the user asked for one specific thing.

**Why:** The SDK hides ordinary Python error messages and shows only a generic "Error executing tool". Using its `ToolError` for our own messages means the AI sees `No product found with SKU 'NOPE'. Use a product search to find the correct SKU.` and can explain it or try again.

## 9. Input validation

**Decision:** Text must be a non-empty string of at most 100 characters. Whole numbers must be inside a range (`limit` 1 to 50, `days` 1 to 365). Booleans are rejected for number fields.

**Why:** Limits stop oversized or meaningless input early. Booleans need an explicit check because in Python `True` is `1` and would pass as a valid number. File paths are fixed in code, so no user input can choose which file is read.

## 10. Testing approach

**Decision:** 49 pytest tests on two levels. The data-layer tests check exact numbers from the sample data (for example Rs 48,700 for the last 7 days) and every bad input. The server tests start the real server and call it like an AI app, checking the five tools, the read-only flags, and the error messages.

**Why:** Exact numbers catch silent logic mistakes. Testing through a real MCP client catches problems that unit tests cannot, such as a wrong tool signature or a hidden error message. The sample data deliberately contains the interesting cases (low stock, out of stock, a product that never sold, similar names) so the tests have something real to find.

## 11. Choosing test clients

**Decision:** The MCP Inspector is the main check. Gemini CLI is the AI client.

**Why:** The Inspector uses no AI, so a result there is repeatable and proves the server is correct. Gemini CLI shows a real model choosing tools. Claude Desktop did not load the local config on this Windows machine, and a paid Claude plan was not an option, so Gemini CLI replaced it. The server works the same with any MCP client.

## 12. Secrets

**Decision:** The server needs no API key and no network access. The Gemini key was set only as a terminal environment variable. Local AI-app settings (`.gemini/`) are in `.gitignore`, and a scan of tracked files for keys found nothing.

**Why:** The safest secret is one the project never needs. A key in a terminal session cannot be committed by accident.

## What was left out on purpose

- Writing tools (record a sale, update stock): need confirmations and an audit log.
- A database: not needed at this size.
- Cost price and profit: not required for the five features.
- Hosted deployment: would need authentication.