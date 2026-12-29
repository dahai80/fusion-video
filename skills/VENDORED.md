# Vendored skills

## cinetic-studio

- Source: https://github.com/Leonxlnx/cinetic (skills/cinetic-studio)
- Vendored at upstream commit: 07e41b2 "Release Cinetic Studio 3.1.0 with the motion design update film"
- Vendored on: 2026-12-29
- Reason: the marketing studio worker (scripts/local-worker.sh) runs the
  skill through the fusion-code CLI; vendoring locks the version and makes
  the repo self-contained (no manual skill install on worker machines).
- Local patch: none. Known upstream bug tracked at Leonxlnx/cinetic#97
  (generated Swift renderers truncate stdout frame streaming; workaround =
  POSIX write loop).
- Update procedure: copy the new skills/cinetic-studio from upstream,
  update the commit pin above, commit.
