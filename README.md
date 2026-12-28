# Logwatch for Home Assistant
A Home Assistant app that watches the logs of a home network (MikroTik, Synology Log Center and others) and reports what matters.

This repository holds only the shell of the app: its description, a Dockerfile and a small launcher. The program itself is downloaded
by the app from a private repository, with a token entered in the configuration of the app. Without access to that repository the app does nothing.

To add it: **Settings > Apps > App store > ⋮ > Repositories**, enter the address of this repository, then install **Logwatch**.
