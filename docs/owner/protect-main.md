# Protect `main`, and switch on two alerts

**Done on 2026-12-30** (F-001-T04, closed): all of it is on. The page stays for the day a setting is lost; the job `protection` of CI turns red then. An agent never changes these settings without the owner's yes.

1. Open <https://github.com/voidbrain/jf-sebastian-army/settings/branches> and choose **Add classic branch protection rule**.
   Expected: a form that asks for a branch name pattern.
2. Pattern `main`. Tick **Require status checks to pass before merging**, search for `check` and pick it. Tick **Do not allow bypassing the above settings**. Save.
   Expected: the list of rules shows `main`.
3. Open the newest pull request, **Checks**, **CI**, and choose **Re-run failed jobs**.
   Expected: `protection` turns green and says `main needs its checks`.
4. Open <https://github.com/voidbrain/jf-sebastian-army/settings/security_analysis>. Enable **Dependabot alerts** and **Dependabot security updates**, and under **CodeQL analysis** choose **Set up**, **Default**.
   Expected: all three show as on, as in the sister projects.

To undo it, delete the rule on the page of step 1, and disable the entries of step 4.
