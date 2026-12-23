# My machine

**Use when** something on the owner's laptop, desktop, phone, TV or home network is broken, slow, full, missing, unwanted or needs setting up.
**Not when** the program is one of the owner's own repositories and its code is wrong. Use build.
**The owner gets** the thing working on their screen, still working after an update and a reboot.

## Read first
- The actual state: version, how it was installed, its logs, and what changed since it last worked.
- The brain's page for this device, and how similar programs are set up here.

## Steps
1. See the problem: reproduce it, take a screenshot, or read the log from when it happened.
2. Check the simple causes first: a recent update, a stopped service, a full disk, a second copy already running.
3. Look for a known fix for this exact version before inventing one.
4. Save the current config before you change it. Never touch browser profiles, encrypted volumes or personal files without a copy.
5. Change one thing at a time, in the program's own settings where possible. Avoid wrapper scripts and background services.
6. Before you stop a service, find out what depends on it. Do not cut the network, or close a program the owner is using. Do the rest, then tell them when to restart it.
7. Before a long build or download, check free memory and disk, and cap what it may use.
8. Try it the way the owner uses it, in the same app and account. A log line or a clean config is not the same as it working. For something visual, look at a screenshot. For a phone or TV, read the state from the device itself.
9. Remove what you downloaded and undo the attempts that did not help.

## Check
Step 1 repeated, and the problem is gone. If only the owner can see or hear it, say exactly what to try, once.

## Ask first
Before deleting personal files or repartitioning.

## Notes
- For disk space, use `df` and look at named folders. A full `du` takes too long here.
- Use the graphical sudo prompt and group the commands into one call.

## Reply
Two or three sentences: fixed or not, what it was, what changed.
