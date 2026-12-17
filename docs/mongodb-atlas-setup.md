# MongoDB Atlas setup (bronze layer for the World Bank JSON)

This takes about 10 minutes. At the end, the 130 World Bank records sit in
MongoDB Atlas as documents in `marketing_bi.worldbank_indicators`, and the
silver step reads them from there.

## What the code expects

| Thing | Value | Where it's set |
|---|---|---|
| Environment variable | `MONGO_URI` | `.env` (copy from `.env.example`) |
| Format | `mongodb+srv://<user>:<password>@<cluster>.xxxxx.mongodb.net/?retryWrites=true&w=majority&appName=<cluster>` | Atlas gives you this |
| Database | `marketing_bi` | `config/settings.py` (created automatically) |
| Collection | `worldbank_indicators` | `config/settings.py` (created automatically) |

You don't need to create the database or collection by hand. The loader
creates them on the first insert.

## 1. Create a free M0 cluster

1. Go to <https://www.mongodb.com/cloud/atlas/register> and sign up (Google sign-in is fastest).
2. Skip or answer the welcome questions, then click **Create** (or **Build a Cluster**).
3. Pick **M0 / Free**. Provider AWS, region close to you (for example `eu-west-1` Ireland, same as our S3 bucket). Leave the name as `Cluster0`.
4. Click **Create Deployment**. It takes 1 to 3 minutes to come up.

## 2. Create a database user

Atlas usually pops up a "Connect to Cluster0" box right after creating the cluster that asks for this. If not, go to **Security > Database Access > Add New Database User**.

1. Authentication method: **Password**.
2. Username: `bi_pipeline` (anything works).
3. Password: click **Autogenerate Secure Password** and copy it somewhere. Use letters and numbers only. Symbols like `@ : / ? #` break the connection string unless you URL-encode them.
4. Role: **Read and write to any database**.
5. Click **Create Database User** (or **Add User**).

## 3. Allow connections from anywhere

Go to **Security > Network Access > Add IP Address**.

1. Click **Allow Access from Anywhere**. This fills in `0.0.0.0/0`.
2. Click **Confirm**.
3. Wait until the entry says **Active** (under a minute).

This is fine for a class demo. After the presentation you can delete that
entry and add only your own IP.

## 4. Get the connection string

1. Go to **Database > Clusters** and click **Connect** on `Cluster0`.
2. Choose **Drivers**, then **Python** and the latest version.
3. Copy the string. It looks like:
   ```
   mongodb+srv://bi_pipeline:<db_password>@cluster0.abcde.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0
   ```
4. Replace `<db_password>` (including the angle brackets) with the password from step 2.

## 5. Put it in `.env`

From the project folder:

```bash
cp .env.example .env     # only if you don't have a .env yet
```

Open `.env` and fill in the line, no quotes and no spaces around `=`:

```
MONGO_URI=mongodb+srv://bi_pipeline:YourPassword123@cluster0.abcde.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0
```

`.env` is in `.gitignore`, so the password never goes to GitHub.

## 6. Test it

```bash
pip install -r requirements.txt

# a) Fetch the World Bank JSON (writes data/raw/worldbank/*.json)
python -m src.extract.extract_worldbank

# b) Load it into Atlas
python -m src.load.load_bronze_mongo

# c) Check what's there
python -m src.utils.mongo_client
```

Step b should end with:

```
Done: 130 records in files, 130 documents in MongoDB
```

Step c should print:

```
Connected to MongoDB Atlas. Database: marketing_bi
marketing_bi.worldbank_indicators: 130 documents
Sample: <country>, <indicator>, <year> = <value>
```

Running the loader again still gives 130, because it upserts on country,
indicator and year instead of inserting duplicates.

Then run the whole pipeline. The silver step will log
`bronze_worldbank: 130 records from MongoDB`, which proves silver is reading
from Atlas, not from the local files:

```bash
python run_pipeline.py
```

## 7. Show it in the presentation

In Atlas, go to **Database > Browse Collections** (or **Data Explorer**), open
`marketing_bi > worldbank_indicators`. You'll see the nested JSON documents
with the `country` and `indicator` sub-objects. Try a filter such as:

```
{ "countryiso3code": "GBR" }
{ "indicator.id": "NY.GDP.MKTP.KD.ZG", "date": "2024" }
```

## If something goes wrong

| Message | Fix |
|---|---|
| `MongoDB rejected the login` | Wrong user or password in `MONGO_URI`. Reset the password in Database Access (letters and numbers only) and paste it again. |
| `Couldn't reach the MongoDB cluster` | Network Access doesn't have `0.0.0.0/0` yet, or it's still Pending. Also, some university or office Wi-Fi blocks port 27017: try a phone hotspot. |
| `MONGO_URI still has the <db_password> placeholder` | Replace `<db_password>` with the real password, angle brackets included. |
| `CERTIFICATE_VERIFY_FAILED` | The code already uses `certifi` for this. If it still shows up on a Mac, run `/Applications/Python\ 3.x/Install\ Certificates.command` once. |
| `MONGO_URI not set in .env, skipping MongoDB load` | `.env` isn't in the project root, or the line is commented out. |
