# What is new in LedgerPro

LedgerPro has two version numbers. The newest is always on top.

| | Where to see it | How a shop gets it |
|---|---|---|
| **Program** | The title of the window, or **Help → About** | By itself since Setup 1.0.3, or **Check Update → Update Now** |
| **Setup** (`LedgerPro_Setup.exe`) | The title of the window, or **Help → About**. Of the file: right-click → Properties → Details | Download the file and open it. Needed once for 1.0.3; later desktop apps come with the program |

---

# Program

## 5.3.1.2 (01-01-2027)

**Corrected**

- The amount of a **debit note** is no longer taken off the cash in the Statement of the user who made it, in the Sale Report or in Supplier Payment.
- **Year Wise** has the sale of the last day of the year, and a year that begins in December has 12 months. **Trend Analysis** has the last day too.
- Estimates from before LedgerPro (2022 to 2025) are no sales any more in Year Wise, Month Wise, Analysis and the other reports. In 5.3.1.1 they were counted.
- **Inventory Wise**, **Trend Analysis** and the bills behind an HSN code take the discount of the whole bill off. They add up to the total of the bills now.
- **Day Wise** shows today when it is opened.
- **Point of Sale**: when the discount box is closed again with F8, the total is without the discount. The box takes only a number, or a number with %. A bill with letters there was saved but not printed.
- **Invoice** and **Quotation**: an item that costs exactly the amount of a tax slab, such as 2500, has the lower GST, as in Point of Sale.
- **Points** are given when 0 was typed as the discount. When a bill with returned goods is cancelled, its points come back.

## 5.3.1.1 (01-01-2027)

**New**

- **Invoice → Invoice** makes an invoice for another business on A4 paper, straight away or with **Convert to Invoice** from an estimate. It has its own numbers, INV-1, INV-2 and so on. Only items with a scanned barcode change the stock. What is not paid at once is credit. On the same day it can be cancelled.
- **Preview** shows the paper before anything is saved. **Enter** goes to the next field.
- The round off is suggested and can be typed. 0 is for none. The pencil changes the words Discount and Packing charge for the shop.
- The usual **terms and conditions** are in Invoice Settings, one text for invoices and one for estimates. The pencil changes them on one paper only.
- A **logo**, a **signature** and the **QR code for payment** can be added in Invoice Settings. They are printed on the papers and are in the PDF. Ticks there choose the papers that have the QR code and the bank details: invoice, estimate, quotation, proforma invoice.
- **10 designs** for the papers, in Invoice Settings. The chosen one is on every paper, and above the paper and in the preview another one can be taken for one print.
- **Invoice Settings** has the order of the columns and switches the GST break-up on or off.
- **Invoice → Quotation** makes an estimate, quotation or proforma invoice on A4 paper, with the GST number of the customer, HSN, CGST and SGST or IGST, and the amount in words. It can be printed or saved as a PDF. It changes no stock and no report.
- Prices can be typed without GST (wholesale) or with GST (retail). **Invoice → Invoice Settings** has the usual title, the bank details and the terms.
- **Sales Order** and **Delivery Challan** are two more titles of a quotation. The goods of a challan leave the stock when it is saved, come back when it is deleted, and are on the invoice after **Convert to Invoice**.
- **Invoice → Credit Notes**. A credit note takes goods back or lowers the price of an invoice. Choose the invoice in All invoices first. Credit notes have their own numbers, CN-1, CN-2, change stock, credit and the sales reports, and are in table 9B of GSTR-1.
- **Purchases → Debit Notes** is for goods that go back to the supplier. Choose some items of a purchase bill, scan barcodes of several bills, or type old goods that have no bill. The goods leave the stock, and the amount is taken off in the supplier account as RETURN.
- A debit note has the transport, the LR number and the LR copy as a photo, scan or PDF. Then it is **On transit**, and it stays in **Pending** until it is complete. After that nothing in it can be changed any more.
- The **credit note of the supplier** belongs to the debit note, with a copy of it. Its amount is the final one: a debit note can be complete only when the goods were received and both amounts match, or when the supplier gives no credit note. Every change of the debit note is kept under **Changes**. In the supplier account it has the date of their credit note.
- The **Super Admin** can cancel a complete debit note and types why. The goods are in stock again and the amount is owed again. It stays in the list as cancelled.
- The Super Admin decides in **Position Permission** who sees these pages. At first it is the Administrator.
- The name, HSN code, GST and price of a scanned item are fixed on these pages, so that the barcode and the name on the paper always belong together. Of an item chosen by its name they can be changed, on that paper only.
- The barcode of a scanned item is shown beside it while the invoice or estimate is made. It is not printed.
- **Check Update** shows what is new in each version, also before the update is installed.
- **+ Add line** is for a new item. It is added to Inventory when you save, with its HSN code.
- A charge for packing or transport has its own box below the discount. It has the GST of the items.

**Changed**

- The backup made before every update is packed as a .zip about an hour later, a third of the size. Only the last 3 of them stay, older ones are deleted. Until now all of them stayed and filled the disk.
- **Settings → Backup** uses the whole width of a large monitor: the files on the left, the settings on the right. On a small one everything stays in one column.
- **Pos Print Template** is gone from the menu. Bills are set up in **Settings → Bill Design**. Nothing changes on the bills.
- An item in **Inventory** that is on a bill, invoice or estimate can no longer be deleted.
- Every entry of the side menu has its own icon.
- **GSTR1 Summary** is made for filing. It has the bills made online and the invoices too, and follows the tables of GSTR-1: invoices to customers with a GST number (4), large invoices to another state (5), all other sales (7), sales without GST (8), credit notes (9B), HSN codes for B2B and B2C (12) and documents issued (13).
- **GSTR1 Summary** tells what to check before filing: a GST number with a typing mistake, items without an HSN code or with a short one, 12% and 28%, and bill numbers used twice.
- **Download Excel** in GSTR1 Summary has one sheet for each table, for the accountant. The Auditor can download it too.
- Sale Graph, Month Wise, Year Wise, Inventory Wise, Trend and Analysis have all bills as well.

**Corrected**

- **GSTR1 Summary** counts with the GST that was charged on the bill. Before, a tax slab was compared with the price of the whole line instead of one piece, and a changed HSN code changed old months too. **The figures of earlier months can differ a little from those you printed before.**
- A discount on an item in **Point of Sale** is taken once from each piece when more than one is sold. Before, the price after discount was saved too low, and the GST lines on the printed bill were too low with it. The total of the bill was always right. Bills made before are not changed.
- **Point of Sale** no longer refuses a right discount when many pieces are sold, for example 10% on 12 shirts. The discount of one piece still can't be more than its price.
- A click on an HSN code in GSTR1 Summary opens its bills again.

## 5.3.1.0 (01-01-2027)

**Changed**

- **Settings → Backup** has two cards now, **Automatic backup to local computer** and **Automatic backup to Google Drive**, each with its own Save button.
- **Backup files** is at the top and shows what is really on the main computer, on the network computer and in Google Drive, 10 on a page.
- A backup can be deleted in the list, except the newest one.

## 5.3.0.9 (01-01-2027)

**New**

- **Settings → Backup** makes backups by itself, every 1, 2, 3, 6, 12 or 24 hours, also while bills are made. It is switched on, every 2 hours, after this update.
- The backups can also be kept on **another computer of the network**. When it is switched off, they wait on the main computer and are copied when it is back. The Super Admin is told at the top of every page.
- A copy can go to **Google Drive**, every night or every second night. Google Drive for desktop must be installed on the main computer.
- Backups are .zip files now, about a third of the size. **Restore** takes a .zip or a .sql file.
- **Keep backups for** 7, 15 or 30 days or 1 year. All of the last 2 days stay, then one a day, and for a year one a month. Backups made with the button are never deleted.
- **About** shows the last backup.

## 5.3.0.8 (01-01-2027)

**Please note**

- **Everybody has to log in once more** after this update.
- **Only for shops with an online copy:** the online program needs this version too. Keep Online sync on Disable until both have it.

**Changed**

- Users have a new kind of id, like all other records. A user made in the shop and another one made online at the same time no longer get the same number, so both are synced. Bills, payments and expenses stay with the user who made them.
- **User Setting** no longer shows a number in front of the name.

**Corrected**

- **About** showed "Not copied yet: 4 records" and the light stayed yellow, although everything was copied. They were left over from an older version.

## 5.3.0.7 (31-12-2026)

**Please note**

- **Only for shops with an online copy:** with 5.3.0.6, please keep Online sync on Disable until this version is installed.

**Corrected**

- While a long sync was running, such as the first one, another sync started every 20 seconds. The computer became slow. Now there is never more than one at a time, and the jobs of the server, such as the SMS to customers, run only once.

## 5.3.0.6 (31-12-2026)

**Please note**

- **Only for shops with an online copy:** the online program and the shop both need this version. The first sync of a day compares everything and takes longer, the others only a moment.
- The update prepares the database for the faster sync. With very many bills, the first start after the update can take a minute longer. No bill or item is changed.

**New**

- **Settings → General Setting → Remote Database Configuration**: **Online sync** switches it on or off, and **Sync every (minutes)** says how often. When you save, LedgerPro tries the address; if it does not work, the sync stays off and you are told.
- **A light in the top bar** shows the last sync: green is fine, yellow is running or waiting, red means that nothing was synced for a long time. A click opens **About**, which tells more. Shops without online sync do not see it.
- **Much faster**: a sync looks only at what changed since the last one.

**Corrected**

- Bills, customers and payments made while there was no internet always reach the online copy, also when another shop has sent something later in the meantime.
- What one shop makes, changes or deletes also reaches the other shops of the same owner.
- When a record was changed in two places, the later change stays.
- A record that could not be copied is tried again at every sync and no longer stops the others.
- Holidays, the items of a Tax Slab and the log of WhatsApp stock orders are synced too. Settings no longer appear twice.

## 5.3.0.5 (31-12-2026)

**Please note**

- **The printer agent (agent.exe) is gone.** The LedgerPro app has printed by itself since Setup 1.0.2, so Windows and antivirus programs no longer ask to allow agent.exe. LedgerPro stops and deletes it when it is opened the first time after the update.
- Bills made in a **browser** on another computer open the Windows print window. To print at once there, use the LedgerPro app.
- **Every position now opens only the pages it has a tick for.** At first these are the pages it had in its menu or as a button on its dashboard. Some positions could open other pages too, by typing the address. When somebody misses a page, tick it in **Settings → Position Permission**.

**New**

- **About** (menu Help, and the menu of the user): the versions, the licence with the email of the Super Admin and the Device ID, and the details of the computer such as Windows, processor, memory, disk and printer. The other computers of the shop show the main computer too. **Copy details** copies all of them, to send when something does not work.
- **Position Permission** (menu Settings, only for the Super Admin): a tick for every page and every position. A page without a tick is not in the menu and does not open, also when its address is typed. Changing an expense, a staff credit or a payment and deleting a leave have ticks of their own.
- **Salary Summary**: the Administrator can look at it now. Only the Super Admin adds or changes a credit.

## 5.3.0.4 (30-12-2026)

**Please note**

- **Cash Balance in the Statement counts the round off correctly now.** A bill of 100.40 paid with 100 was counted as 99.60, so a cashier who had counted right saw a small shortage or excess. Days that are closed already keep their saved numbers, also in the Sale Report.

**New**

- **Bill Copy**: click a recent bill to open it. The payments always belong to the bill on the page; bills that cannot be changed any more only show them.
- **Bill List**: Today and Yesterday, a summary of the day, cancelled bills are marked, and a click opens the bill in Bill Copy.
- **Statement**: larger boxes for counting the cash, Enter goes to the next one, and Short, Excess or Correct is shown clearly. Finish asks first, and tells when nothing was counted yet.
- **Expenses** and **Staff Credit**: adding is at the top, with totals below. Staff Credit asks when more is given than the staff can still get.
- **Bundle**: everything is in line, and the list has more space.

**Corrected**

- Expenses: Refresh or a double click no longer saves an expense twice. Staff Credit: a double click no longer saves a credit twice.
- No staff credit can be added after the cash counter of the day is closed.
- Bill Copy: after opening an older bill, the payments of the bill before stayed on the page and could be changed by mistake.
- Bill List: Sale is the amount before the round off, and the time is right.
- Statement: Credit Received showed the date. It is 0.00 until credit payments are recorded.
- The menu Others no longer has the downloads for the printer agent and the client installer. Setup brings both.

## 5.3.0.3 (30-12-2026)

**Please note**

- **LedgerPro now updates by itself**, once Setup 1.0.3 is installed. Please open the newest Setup once on every computer of the shop, first on the main computer. Until then everything stays as it is: **Check Update → Update Now**.

**New**

- The main computer downloads a new version in the background, while billing goes on. It is installed the next time LedgerPro is started, after a backup. The window says **Software is updating. Please wait...** with a progress bar.
- The other computers wait until the main computer is ready, and then take the newest desktop app from it. They need no internet for that.
- When the power fails during an update, LedgerPro puts itself in order the next time it is opened. A version that does not work on a computer is taken back, and the shop goes on with the earlier one.
- **Update Now** is still there for those who do not want to wait. A computer that is never switched off gets the new version when LedgerPro is started again.

## 5.3.0.2 (30-12-2026)

**Please note**

- **The bill of every shop changes to the design Classic**, also in shops that printed the old bill until now. Another design is one click away: **Settings → Bill Design → Set default**. Users for whom a design was already chosen keep it. A logo in the old bill is not on the new one.

**New**

- Bills are printed without the separate printer agent (agent.exe), which some antivirus programs block. On the main computer this works after the update; the other computers need Setup 1.0.2. Until then they print as before.
- With Setup 1.0.2, each computer has its own **printer** and **Silent Print** switch at the top of the LedgerPro window, on the POS page. Until they are used, bills are printed as before. **Preferred Printer Name** and **Windows Silent Printing** are then no longer shown in **User Setting**; what is saved stays.
- When a bill cannot be printed, LedgerPro tells why and offers **Print with Windows**. The bill is saved in any case.
- **Letter mode** and **Picture mode** for each bill design (Settings → Bill Design → Silent Print). Letter mode prints the printer's own letters, which are much sharper; it is now the usual one. Picture mode prints the bill as before, with the chosen font and boxes. Bills with Tamil always use Picture mode.
- GST on the new bill designs has two separate choices: **GST under each item** (show or not) and **GST at the end** (none, one line or a table).
- **Settings → Bill Design → Print**: the printer is chosen from a list; its name need not be typed any more. Only a browser on another computer still asks for the name.
- Shop name, address, phone, GST number and the last lines of the bill (THANK YOU! VISIT AGAIN!) are now changed at the top of **Settings → Bill Design** for all designs. The saved text of silent printing stays. **Change** on a design has them too, so everything on the paper is changed on one page, with the bill beside it.
- **Pos Setting** is gone. What it had is at the top of **Settings → Bill Design**, and **Round Off** is in **General Setting**, where it was too. The old bill cannot be chosen any more; it is printed only if a design cannot be drawn, so that no customer is left without a bill.
- **Set default** in **Settings → Bill Design**: one design for the whole shop. There is always a default; until another one is set it is Classic. A single user can have another design in **User Setting**.
- **QR code on the bill** is switched on or off for the whole shop at the top of **Settings → Bill Design**. Until it is used there, the choice of each user in User Setting counts.
- **Bundle** page: search by date and supplier, Today, Yesterday and All history, with totals. **Bundle Report** has the same.
- **IP Address** in User Setting now works: this user can use LedgerPro only on that computer. Empty means every computer. Super Admin is never limited. **Please check the saved addresses after the update**; earlier versions saved them without using them.
- **Documentation** opens the guide inside the program, also without internet.

**Corrected**

- User Setting: an empty IP address no longer shows and saves the word "None".
- Bundle page: wrong dates and amounts are explained, a double click saves only one entry, and the Tab key works.

## 5.3.0.1 (30-12-2026)

**New**

- 11 bill designs for 3 inch paper. Super Admin chooses one for each user in **User Setting**. Without a choice, the old bill is printed as before.
- New page **Settings → Bill Design**: change a design, copy it as your own, choose font, thickness and content size, and print a sample.
- The designs work with Windows printing and with silent printing. Silent printing needs Setup 1.0.1 on the computer with the printer; until then the old bill is printed.
- Super Admin has print settings too.
- A new shop is shown its first steps: HSN code, first item, first bill.

**Corrected**

- An item cannot be saved without an HSN code any more; a message tells what is missing.
- After a new installation or a restored backup, the browser no longer holds on to a shop that is not there.

## 5.3.0.0 (29-12-2026)

**New**

- New shops: sign up with email, 30 free days, enter the company, start billing.
- New look of the login, sign-up and activation pages. Login errors are explained.
- A notice before the subscription ends.
- The shop's own name on the bill.

**Corrected**

- Shops without a GST number get bills without GST lines.

---

# Setup

## 1.0.4 (31-12-2026)

- The printer agent (agent.exe) is no longer installed, and the one of an earlier Setup is deleted.
- The title of the window shows the versions of the app and of the program.

## 1.0.3 (30-12-2026)

- LedgerPro updates by itself: the program and the desktop app, on all computers of the shop.
- A progress bar while an update is installed, and **Main computer is updating** on the other computers.
- When this version of the program is installed already and complete, Setup does not download it again.

## 1.0.2 (30-12-2026)

- The desktop app prints the bills itself, without the printer agent.
- On the POS page, choose the printer of the computer at the top of the window. A later change is asked for first.
- **Silent Print** beside it: on prints at once, off opens the Windows print window. LedgerPro asks before it is switched.
- The printer agent stays for bills made in a browser on another computer. When it is blocked, it no longer shows an error window.

## 1.0.1 (30-12-2026)

- New printer agent: silent printing can print the new bill designs. The old bill is printed as before.
- The Setup file shows its own version.

## 1.0.0 (29-12-2026)

- The first version: one file for every computer of the shop, main computer or another computer.
- Installs the desktop app, the newest version of the program and everything it needs.
- A shop that has LedgerPro already keeps its bills, items, pictures and licence. A backup is made first.
- Updates with **Check Update** run in the background. When an update fails, the earlier version is put back.
