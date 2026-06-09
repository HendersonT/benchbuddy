# BenchBuddy User Guide

A practical guide for Example Lab members.

## 1. Getting Started

### Logging In

Open BenchBuddy in your browser. If you are not already signed in, you will see the login page. Enter the email address and password provided by your lab admin, then click **Sign in**.

If you have trouble logging in, contact your lab admin to verify your account is active.

### Navigating the Dashboard

After logging in you land on the **Dashboard**. It gives you a snapshot of the lab at a glance:

- **Summary cards** across the top show total parts, total stock items, and pending purchase orders.
- **Low Stock Alerts** lists parts that have fallen below their reorder threshold.
- **Recent Activity** shows the latest stock transactions (received, consumed, adjusted, moved).
- **Due Chores** highlights lab chores that need attention today.
- **Recent Experiments** links to the five most recent experiment entries.
- **Equipment Alerts** flags instruments with expiring certifications.
- **Reorder Suggestions** shows burn-rate analysis for items running low.
- **Active Projects** lists current research projects.

Use the **search bar** in the top-right of the dashboard to quickly find any part by name, IPN, or description. Pressing Search takes you to the Inventory page with your query applied.

### Sidebar Navigation

The left sidebar organizes the app into sections:

- **Dashboard** -- the home page described above.
- **Inventory** -- parts, suppliers, purchase orders, order requests, locations, and the freezer map.
- **Lab Work** -- experiments, protocols, plasmids, and primers.
- **Operations** -- Lab Chores, equipment registry, onboarding, and projects.

> **Deprecated (2026-05-29):** Chores are now Tasks. The old Chore pages
> (`/chores`) redirect to the **Lab Chores** board under Tasks, and the
> sidebar "Lab Chores" link points there. The legacy Chore API endpoints
> still respond but emit a `Deprecation` header and will be removed in
> Deploy 3 (~2 weeks).
- **Admin** -- spending dashboard and barcode scanner.

Click any item in the sidebar to navigate to that page.

## 2. Inventory

### Browsing Parts

Go to **Inventory** in the sidebar. You will see a searchable, paginated table of all catalog parts. Each row shows the part name, IPN (internal part number), category, and current stock level.

- **Search**: Type a keyword into the search box and press Enter or click Search to filter results.
- **Filter by category**: Click a category in the left-hand category sidebar to show only parts in that category.
- **View details**: Click any row to open the Part Detail page, where you can see stock items, transaction history, price history, and linked suppliers.

### Understanding Stock Levels

Each part can have one or more **stock items** -- physical bottles, tubes, or boxes on the shelf. On the Part Detail page, stock items show their quantity, lot number, expiry date, location, and status (in stock, low, expired, or depleted).

The **transaction history** below shows every stock change: received shipments, consumed amounts, adjustments, and moves. This ledger is append-only, so you always have full traceability.

### Freezer Map

Go to **Freezer Map** in the sidebar. Select a freezer or storage box from the location dropdown. The page displays a visual grid of that container's positions. Occupied cells show the item name; empty cells are available. Click any occupied cell to see what is stored there.

## 3. Order Requests

### Submitting a New Request

1. Go to **Order Requests** in the sidebar.
2. Click the **New Request** button in the top-right corner.
3. Fill out the form:
   - **Description** (required): What you need to order (e.g., "FBS, 500 mL, Thermo Fisher cat# 10082147").
   - **Quantity** (required): How many units you need.
   - **Urgency**: Select Routine, Urgent, or Critical.
   - **Justification**: Explain why the order is needed (optional, but helps the lab manager prioritize).
4. Click **Submit Request**.

Your request goes straight to the lab manager — there is no separate approval gate. The status flow is:

| Status | Meaning |
|--------|---------|
| Submitted | Sent to the lab manager. Default for new requests. |
| Ordered | Lab manager has placed the order externally. |
| Received | Items have arrived in the lab. |
| Deferred | Postponed or needs more info — see comments. |
| Cancelled | Won't be fulfilled — see comments. |

### Tracking Your Requests

On the **Order Requests** page, use the status dropdown to filter by any stage. Click any row to open the request detail page and see its full history and any comments.

## 4. Experiments

### Logging a New Experiment

1. Go to **Experiments** in the sidebar.
2. Click **New Experiment**.
3. Fill out the form:
   - **Title** (required): A short name for the experiment (e.g., "PEI Transfection p109").
   - **Experimenter** (required): Your name.
   - **Protocol**: Optionally select the protocol you followed from the dropdown. This links your experiment to a specific protocol version.
   - **Notes**: Free-text field for conditions, observations, or anything worth recording.
   - **Tags**: Comma-separated labels for easy filtering later (e.g., "transfection, CD22").
4. Click **Create Experiment**.

You are taken to the Experiment Detail page. From there you can add materials used and attach results (gel images, measurements, etc.).

### Viewing Experiment History

The **Experiments** page shows all logged experiments in a filterable table. You can filter by:

- **Search**: keyword match on title or notes.
- **Status**: in progress, completed, failed, or abandoned.
- **Experimenter**: filter to a specific person.

Click any experiment to view its full detail, including the protocol followed, materials consumed (planned vs. actual), attached results, and notes.

## 5. Protocols

### Browsing the Protocol Library

Go to **Protocols** in the sidebar. You will see a searchable list of all lab protocols. Each entry shows the protocol name, category (molecular biology, cell culture, assay, general), author, and current version number.

- **Search**: Type a keyword to filter protocols by name or description.
- **Filter by category**: Use the category dropdown to narrow results.

### Viewing Protocol Steps

Click any protocol to open its detail page. This shows:

- **Steps**: An ordered list of instructions. Each step includes a title, description, estimated duration, required materials, equipment, and any safety warnings.
- **Version history**: A timeline of all versions with changelogs. Protocols use immutable versioning -- editing a protocol always creates a new version. Old experiments still reference the exact version that was followed.

Click a previous version in the history to see what the protocol looked like at that point.

## 6. Onboarding

### Viewing Your Checklists

Go to **Onboarding** in the sidebar, then click **My Onboarding** (or navigate directly if assigned). This page shows all onboarding checklists assigned to you.

Each checklist card displays:

- The checklist name and due date.
- A progress bar showing how many required items you have completed.
- Your current status (in progress, completed, or overdue).

### Completing Items

Below the progress bar, each checklist lists its items grouped by category (safety, equipment, protocols, access, admin). To mark an item complete:

1. Click the **checkbox** next to the item.
2. The item gets a strikethrough and the progress bar updates automatically.

Required items are marked with a red asterisk. Complete all required items to finish the checklist. You cannot uncheck a completed item, so verify before clicking.

## 7. Barcode Scanner

### Scanning QR Codes

Go to **Scanner** under the Admin section in the sidebar.

1. Click **Start Camera**. Your browser will ask for camera permission -- allow it.
2. Point your camera at a BenchBuddy QR code label on a reagent bottle, freezer box, or piece of equipment.
3. When the code is detected, the scanner resolves it and shows the item type and name.
4. Click **View Item** to navigate directly to that item's detail page.
5. Click **Scan Again** to scan another code.

### Manual Entry

If the camera is not available or you want to type a code manually, use the **Manual Entry** section below the camera area. Type or paste the barcode value (e.g., `BB:part:abc123-...`) and click **Look Up**.

### Supported Formats

- **BenchBuddy QR codes**: Format is `BB:type:uuid` where type is `part`, `stock`, `equipment`, or `location`.
- **Commercial barcodes**: UPC/EAN barcodes are matched against supplier part SKUs. If no match is found, you can search the inventory manually.

## 8. Notifications

The bell icon in the top bar shows new in-app notifications: order updates, low-stock alerts, chore reminders, and system messages. Click it to mark items read or jump to the related record.

### Notification Preferences

Go to **Settings > Notifications** to control delivery:

- Toggle each event type (order status, chore reminders, low stock, etc.) per channel.
- **In-app** is always on.
- **Telegram** is opt-in — see the section below.
- **Quiet hours** suppress external delivery (Telegram) during a daily window. In-app notifications still appear.

### Connecting Telegram

If the lab admin has set up the BenchBuddy Telegram bot, you can have notifications DM'd to you:

1. On the **Notification Preferences** page, scroll to the **Telegram** card.
2. Click **Connect Telegram**. The page generates a one-time bind code (valid for 15 minutes).
3. Click **Open in Telegram** (deeplink) — Telegram opens with the bot and the code prefilled. Send the message.
   - If the deeplink doesn't open, copy the code and DM the bot manually with `/start <code>`.
4. The bot replies "✓ Connected" and the BenchBuddy page automatically flips to **Connected**.
5. Toggle the **Telegram** column on the events you want to receive there. Save preferences.

To stop receiving DMs, click **Disconnect** on the Telegram card.
