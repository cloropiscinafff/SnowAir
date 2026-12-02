# Troubleshooting

When something doesn't work, start with **Help › Save Troubleshooting Report…** in
SnowAir. It writes *SnowAir report.txt* to your Desktop with:

- the Mac model and the Mac OS X version
- the AirPort status (`airport -I`) and whether the Mac has a real IP address
- every network in range: how SnowAir classified it, and the raw security data the router sends
- the last entries of SnowAir's log

It never contains passwords. Attach it to a [bug report](../../../issues/new/choose).

---

### Is automatic reconnect working?

- The status line says *Connected to "…" — reconnects automatically after sleep* when it's on.
- *Help › Show Log* shows each reconnect, for example
  `Casa Mia (mixed, ch 6, -52 dBm): join as WPA2 -> 0` followed by `Casa Mia: connected`.
- After waking, allow 10–20 seconds. If nothing appears in the log, save a report: it shows
  whether the reconnect job is loaded and which networks it has saved.

### "The network … requires a password", then "Couldn't join"

- Check the password. Wi-Fi passwords are case-sensitive and 8 to 63 characters long.
- On mesh systems and repeaters, wait a few seconds and try again. SnowAir tries the
  three strongest access points with that name.
- If the password is definitely right, save a report. Look for the line starting with
  `---` that names your network, and the log lines below it.

### My network is greyed out and says "WPA3 only"

The router accepts only WPA3, which Snow Leopard's Wi-Fi driver can't do. In the router's
settings, change the security to **WPA2/WPA3** (sometimes called *mixed*, *transition* or
*compatibility* mode), or turn on a **guest network** with WPA2. Most ISP routers have one of
these options under *Wi-Fi › Security*.

### It says "WPA2 + required PMF"

The router *requires* Protected Management Frames (802.11w). Set PMF to **optional**
(sometimes *capable*) in the router settings.

### The AirPort menu still asks me for a user name

That's Snow Leopard's own AirPort menu, not SnowAir. For WPA2/WPA3 networks use SnowAir's
**Join**. If the Mac keeps trying the network by itself and showing that box, select the
network in SnowAir and click **Forget** to remove Snow Leopard's own entry, then
**Join** it from SnowAir again.

### No networks appear

- Make sure AirPort is on. If it's off, SnowAir shows **Turn AirPort On**.
- Click **Refresh**.
- If the status line says *Couldn't look for networks*, save a report.

### The menu bar says "Python" instead of "SnowAir"

The link inside the app to Snow Leopard's Python didn't survive copying, which can happen
with some unzip tools or file-sharing services. SnowAir still works. To fix it, copy the app
from the disk image again with the Finder.

### "SnowAir can't be opened" / nothing happens

- SnowAir needs Mac OS X 10.6, which includes Python 2.6 and PyObjC.
- Open *Console* (Applications › Utilities) and look for lines mentioning SnowAir or Python.
- Run it from Terminal to see errors directly:

  ```sh
  /Applications/SnowAir.app/Contents/MacOS/SnowAir
  ```

### Command-line checks

These are useful for a bug report:

```sh
# networks around you and how SnowAir classifies them (the name is the last column)
/usr/bin/python /Applications/SnowAir.app/Contents/Resources/snowair.py scan

# SnowAir's log
tail -50 /var/log/snowair.log
```
