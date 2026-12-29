# Logwatch
Receives syslog from the devices of a home network, evaluates it against rules and reports what matters. Alerts are shown on the page of the app,
for administrators only. Entities in Home Assistant hold no text of an alert, only the status and counts.

## What you need
- Access to the private repository with the program, and a GitHub token for it: **Settings > Developer settings > Personal access tokens > Fine-grained tokens**,
  repository access only that repository, permission **Contents: read-only**.
- The **Mosquitto broker** app with the MQTT integration, for the entities and phone notifications. The app finds the broker by itself.
- `network.toml` with the addresses of your network. A new one is made from `config/network.example.toml` in the repository of the program.

## Installation
1. Install the app. On the **Configuration** tab enter the GitHub token and, if you have a Synology with Log Center, its address. Save.
2. Start the app and watch the **Log** tab: `Installing the program`, then `No settings yet`.
3. Open the page of the app (**Open web UI**) and choose `network.toml`. When moving from a container, stop the container first and add
   `my-rules.toml`, `data/logwatch.db` (history) and `data/panel.json` (what you set on the page) as well.
4. On the **Info** tab turn on **Show in sidebar** and **Watchdog**.
5. Point the devices at Home Assistant: on a MikroTik, the address of the logging action (UDP 5514).

The files then live in the configuration folder of the app (`addon_configs/…_logwatch`): `network.toml`, `my-rules.toml` and the daily `summaries`.
Restart the app after you change one. The app keeps its own copy of the two settings files and puts them back if `network.toml` disappears from that folder.

## Messages from Synology Log Center
Home Assistant cannot read the Log Center of a Synology directly. A small container on the Synology hands the messages over.
It is plain Python and the one file `forwarder.py`: no MQTT, no settings file, no password, no token, nothing to build.
1. On the Synology make a folder, for example `docker/logwatch-forwarder`, and put two files from the repository of the program there:
   `app/forwarder.py` and `forwarder/docker-compose.yml`.
2. In `docker-compose.yml` fill in the address of Home Assistant and the folder of Log Center.
3. Container Manager > Project > Create, choose that folder. Its log says `Forwarding: the app at … takes messages`.
- It connects to TCP 5514 of Home Assistant. The app accepts only the address entered in its configuration.
- Nothing is lost while Home Assistant is down, the container waits and delivers afterwards. A message can rarely come twice.
- At its first start it also hands over the last 14 days. Those are used for suggestions, never for alerts.
- Devices listed in `[sources]` send their logs to the app themselves; their copies from Log Center are dropped.
- `binary_sensor.logwatch_log_center` tells whether it is connected. After 10 minutes without it the app raises the alert
  "The Synology stopped handing Log Center over".
- It does not update itself and needs no access to GitHub. If the program ever needs a newer `forwarder.py`, its release notes say so:
  replace the file and restart the project.
- The messages travel through the home network unencrypted, like syslog itself.

## The page
- **Alerts:** turn a rule off, mute one message, name a new device, or see the logs around an alert.
- **Daily:** the last 14 days one by one.
- **Logs:** search all messages of the last 14 days. Passwords and keys are masked before the search looks at the text.
- **Firewall:** which devices tried to connect where. It appears once a router sends such messages: on a MikroTik give the firewall rule
  `log=yes log-prefix=CAMS__` and add `/system logging add topics=firewall regex="CAMS__" action=logwatch`.
- **Devices:** who sends logs and who went silent, and how many days Logwatch already knows. After 14 days it reports what is not usual for a device.
- **Suggestions** and **Rules:** what can be watched and what is watched.
- **Phone:** which alerts reach the phone, quiet hours and a test. The automation `logwatch_phone.yaml` from the repository of the program delivers them;
  it is set up once, with the name of the phone in it.

## Updates
- **The program:** the entity **Update** of the device **Logwatch**, or "Check for updates" on the page. A new version is tried for a minute;
  if it does not work, the previous one and its database return. The page is a part of the program and is updated with it.
- **This app** (the shell around the program) changes rarely. Home Assistant offers its update among the other apps.
- `binary_sensor.logwatch_update_problem` turns on when a check or an update fails, for example when the token expires.

## Backups
A backup of the app holds the settings, the history and the GitHub token. The history is copied right before the backup.
The messages received from Log Center and those kept for the search are left out; after a restore the forwarder goes on where it stopped.

## Who can read what
- The page is opened through Home Assistant, which lets in administrators only. Its port (28099) answers only the Supervisor, not the home network.
- The topic `logwatch/alert` carries the text of alerts for phone notifications. Whoever can connect to the MQTT broker can read it.

## When something does not work
- `Cannot install the program: GitHub answered 401/404`: the token is wrong, expired, or has no access to the repository. Correct it and restart the app.
- `Forwarder: refused …` in the log of the app: the address in the configuration is not the one the Synology connects from.
- The test from the tab Phone does not arrive: the automation `logwatch_phone.yaml` is missing in Home Assistant or has another phone in it.
- `Ignoring unknown source …`: add the device to `[sources]` in `network.toml`.
