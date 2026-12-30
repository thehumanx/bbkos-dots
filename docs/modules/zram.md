# Module: zram

Applied: 2026-10-18 (Task 3). Script: `scripts/task03-zram-fwupd-fish.sh`.

## What is configured

`/etc/systemd/zram-generator.conf`: `[zram0]`, `zram-size = ram / 2` (about 15.4 GiB), `compression-algorithm = zstd`, `swap-priority = 100`.

The kernel uses swap devices in priority order, so zram (100) is used before the on-disk swapfile (-2). The 32 GB swapfile is kept for **hibernation**: the kernel resumes from the `resume=`/`resume_offset` swapfile, not from zram.

## Why

| Option | Pros | Cons |
|---|---|---|
| **zram + swapfile** (chosen) | Fast compressed RAM swap under memory pressure, no SSD wear for swapped pages, hibernation unaffected | Uses a little RAM when swapping |
| swapfile only | Simplest | Slow, writes to the SSD under pressure |
| zswap | Compression in front of the swapfile | Still ends up on disk, and the pool is harder to reason about |

The size is a cap, not an allocation: zram uses RAM only for pages actually swapped (empty it costs a few KiB).

## Verification (2026-10-18)

- `zramctl` shows `/dev/zram0` zstd 15.4G; `swapon --show` lists zram0 at priority 100 above `/swap/swapfile` at -2.
- Hibernate/resume test (2026-10-18): `systemctl hibernate` then power on resumed the same boot (one boot ID across the hibernate, session intact) with zram active, so `resume=` from the swapfile is unaffected. Wake took about 10-15 s end to end, mostly firmware plus the GRUB menu countdown (see `grub.md`), not the image read.

## zswap off (2026-12-24)

The kernel turns zswap on by itself, in front of zram. Measured 2026-12-24 with 8.3 GB swapped: zswap held 7.9 GB (in 2.0 GB of memory) and zram 18 MB, so zram did nothing. A trial with zswap off on 2026-12-22 ended with the next restart, before any hibernation.

`scripts/task18-swap.sh` (owner: "fix memory compression overlap") makes it one compressed swap:
- `/etc/tmpfiles.d/50-bbkos-zswap.conf` writes `N` at every boot. Not a kernel option, so GRUB is not touched.
- `/etc/sysctl.d/50-bbkos-swap.conf`: `vm.page-cluster = 0` (read back one page, not eight: zram is not a disk), `vm.watermark_boost_factor = 0`, `vm.watermark_scale_factor = 50` (Omarchy's value for 32 GB). `vm.swappiness` stays 60.

What zswap already holds stays there until a restart. Expect a tidier setup, not a faster feel. Whether it shortens the preparation for hibernation (3 to 164 s before, `docs/audit/2026-12-22-audit.md`, F22) is open: compare the "Allocated ... in N seconds" lines of `journalctl -k -g "PM: hibernation"` after about five long lid closes. **Applied 2026-12-24** by the owner: zswap reads `N`, the settings are live and both files are in `/etc`. **Not verified:** that it stays off after a restart.

**Result of the five-day sleep test (2026-12-23 13:44 to 12-28, one session, no restart, kernel 7.3.9):** 9 sleeps, 9 wakes; 7 of them went on to hibernation after 60 min, 6 of those with zswap off. Preparation ("Allocated ... in N seconds") for those six: 4.1, 6.3, 9.4, 8.9, 18.3 and 7.4 s, for images of 11.7 to 13.2 GB. The very long ones (up to 164 s before) did not come back in six; that is few, and the one with zswap still on in this session took 6.2 s, so the change is not proven to be the reason. Battery, on the sleeps without the charger: 2.5 to 4.0% for a night of 6.6 to 8.6 h (0.22 to 0.26 W on average), 2.6% for 64 min and 1.0% for 26 min: nearly all of it goes in the hour of suspend before hibernation (1.2 to 1.4 W).

## Undo

Delete `/etc/systemd/zram-generator.conf`, then `systemctl daemon-reload` and `swapoff /dev/zram0`. For zswap and the swap settings: `sudo bash scripts/task18-swap.sh --undo`.
