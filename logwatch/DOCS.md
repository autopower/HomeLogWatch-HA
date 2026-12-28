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
Restart the app after you change one.

## Messages from Synology Log Center
Home Assistant cannot read the Log Center of a Synology directly. The Logwatch container on the Synology stays and hands the messages over:
add `forward_to = "ADDRESS_OF_HOME_ASSISTANT"` to `[settings]` in its `network.toml` and restart it. It then does nothing else.
- It connects to TCP 5514 of Home Assistant. The app accepts only the address entered in its configuration.
- Nothing is lost while Home Assistant is down, the container waits and delivers afterwards. A message can rarely come twice.
- At its first start it also hands over the last 14 days. Those are used for suggestions, never for alerts.
- In Home Assistant it is the device **Logwatch forwarder**, with a status and its own update.
- The messages travel through the home network unencrypted, like syslog itself.

## Updates
- **The program:** the entity **Update** of the device **Logwatch**, or "Check for updates" on the page. A new version is tried for a minute;
  if it does not work, the previous one and its database return. The page is a part of the program and is updated with it.
- **This app** (the shell around the program) changes rarely. Home Assistant offers its update among the other apps.
- `binary_sensor.logwatch_update_problem` turns on when a check or an update fails, for example when the token expires.

## Backups
A backup of the app holds the settings, the history and the GitHub token. The history is copied right before the backup.
The messages received from Log Center are left out; after a restore the forwarder goes on where it stopped.

## Who can read what
- The page is opened through Home Assistant, which lets in administrators only. Its port (28099) answers only the Supervisor, not the home network.
- The topic `logwatch/alert` carries the text of alerts for phone notifications. Whoever can connect to the MQTT broker can read it.

## When something does not work
- `Cannot install the program: GitHub answered 401/404`: the token is wrong, expired, or has no access to the repository. Correct it and restart the app.
- `Forwarder: refused …`: the address in the configuration is not the one the Synology connects from.
- `Ignoring unknown source …`: add the device to `[sources]` in `network.toml`.
