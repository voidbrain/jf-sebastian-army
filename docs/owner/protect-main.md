# Protect `main`, and switch on two alerts

For F-001-T04. The repository is new, so GitHub still lets anyone with access put a change on `main` while its checks fail. The harness refuses that: the job `protection` of CI stays red until this setting is on. An agent never changes it.

The check has to have run once before GitHub offers it, so open the first pull request before you start.

1. Open <https://github.com/voidbrain/jf-sebastian-army/settings/branches> and choose **Add classic branch protection rule**.
   Expected: a form that asks for a branch name pattern.
2. Pattern `main`. Tick **Require status checks to pass before merging**, search for `check` and pick it. Tick **Do not allow bypassing the above settings**. Save.
   Expected: the list of rules shows `main`.
3. Open the first pull request, **Checks**, **CI**, and choose **Re-run failed jobs**.
   Expected: `protection` turns green and says `main needs its checks`.
4. Open <https://github.com/voidbrain/jf-sebastian-army/settings/security_analysis>. Enable **Dependabot alerts** and **Dependabot security updates**, and under **CodeQL analysis** choose **Set up**, **Default**.
   Expected: all three show as on, as in the sister projects. They do not hold back the first pull request.

To undo it, delete the rule on the page of step 1, and disable the entries of step 4.
