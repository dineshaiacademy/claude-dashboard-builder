# Configure Naya in Claude Desktop

Open **Settings → Desktop app → Manage** next to **Extensions**, select **Naya · Report & Dashboard Studio**, then open **Configure**. In older layouts, open **Settings → Extensions**. Start with the database connection. You can add a publishing destination after local reporting works.

![Naya’s row in Claude Desktop Extensions, with the Configure button on the right](screenshots/configure-entry.png)

The screenshots show Claude Desktop on Windows with blank or example values. Field help text can vary by extension version.

## 1. Configure the database type

### Before entering settings

In **Configure**, the **Database type**, **Database host**, and **Port** fields are blank on a fresh setup. Type the value for your database from the reference table below.

![Naya’s Configure page showing the Database type, Database host, and Port fields](screenshots/configure-database.png)

### After entering settings for SAP HANA Cloud

Type `hana`, enter your HANA Cloud SQL hostname, and use your assigned SQL port. The screenshot uses `hana.example.com` and port `443` as examples. Enter your own read-only login and choose one of the credential options below. Keep **Use TLS encryption** enabled for HANA Cloud. For Docker or on-premises HANA, use the hostname and SQL port that the computer running Claude can reach.

![Completed SAP HANA Cloud example showing hana as the database type, hana.example.com as the host, and 443 as the port](screenshots/configure-database-hana.png)

### After entering settings for a local SQLite file

Type `sqlite` and enter the full path to an existing SQLite database in **Database / service name**. The screenshot uses `C:/Reports/sample-sales.sqlite` as an example. Leave **Database host**, **Port**, **Read-only user**, and **Database password** blank.

![Completed SQLite example showing sqlite as the database type and a local file path, with host, port, and user blank](screenshots/configure-database-sqlite.png)

### Field reference for all supported databases

| Database | Enter in **Database type** | Default port | Enter in **Database / service name** |
| --- | --- | --- | --- |
| SAP HANA | `hana` | `443` for HANA Cloud | Use the database name if your administrator supplies one. For Docker or on-premises HANA, enter the SQL port reachable from this computer in **Port**. |
| PostgreSQL | `postgres` | `5432` | Database name, such as `analytics`. |
| SQL Server or Azure SQL | `sqlserver` | `1433` | Database name, such as `Reporting`. |
| MySQL | `mysql` | `3306` | Database name. |
| MariaDB | `mariadb` | `3306` | Database name. |
| Oracle | `oracle` | `1521` | Oracle service name. |
| SQLite | `sqlite` | Leave blank | Full path to an existing `.sqlite` or `.db` file. Leave host, user and password blank. |

For server databases, enter the hostname or IP address and a read-only login. Follow your administrator’s TLS settings. **Default schema** is optional. Use the existing **More connections** file picker for named connections or a custom SQLAlchemy connection.

### Choose how to enter credentials

![Blank Database password field, Use TLS encryption toggle, and More connections file picker](screenshots/configure-credentials.png)

- **Configure form**. You can enter the password in the form. Claude Desktop may show saved passwords and Microsoft Graph client secrets as plain text under **Advanced options → Environment variables**.
- **SAP HANA Secure User Store**. With the SAP HANA Client installed, run `hdbuserstore -i SET HANA_REPORTS HOST:PORT READ_ONLY_USER`. Enter the password at the prompt. Choose a password-free `connections.json` with a `hana://userkey=HANA_REPORTS` URL under **More connections** and leave the form password blank.
- **Other server databases**. Use a password-free `connections.json` with `password_env` and have your secret manager provide that variable to the server. Leave the form password blank. [Credential setup and connection file examples](https://github.com/dineshaiacademy/claude-dashboard-builder/blob/main/plugins/server/docs/runtime-requirements.md#passwords-and-secrets)

## 2. Save and run your first test

Scroll down and select **Save**. Open a new chat and ask **“Naya, test my database connection and show its default schema.”** A successful test confirms that Naya can run a read-only query on the database. If the test fails, use the error to check the database host, SQL port, login, and TLS settings. Ask **“Naya, show credential setup for SAP HANA”** or substitute your database type to see the matching instructions. Drivers for SAP HANA, PostgreSQL, SQL Server, and Oracle download on first use and require internet access.

## 3. Choose where reports go

![Default publish destination, optional Microsoft Graph fields, and the Save button](screenshots/configure-delivery.png)

| Destination | Fields to fill in |
| --- | --- |
| Default local output | Leave **Default publish destination** blank. Find output under `ReportDashboardStudio/output` in your home folder, or choose a **Working folder** to change the location. |
| Local, OneDrive-synced, or SharePoint-synced folder | Enter its local absolute path in **Default publish destination**. A signed-in sync client handles the cloud copy. Leave the Microsoft 365 fields blank. |
| Direct SharePoint delivery through Microsoft Graph | Enter the document-library folder URL in **Default publish destination** and use the tenant ID, client ID and client secret for the app approved by your administrator. |
| Connected Microsoft 365 app in Claude | Leave the Graph fields blank and ask Claude to send the generated file through the connector if it supports that transfer. |

Test with a small workbook and verify that it arrives in the exact folder. For unattended delivery, use a local or synced folder that the scheduler account can access, or configure approved Microsoft Graph access. [Microsoft 365 delivery guide](https://github.com/dineshaiacademy/claude-dashboard-builder/blob/main/plugins/server/docs/microsoft365-setup.md)
