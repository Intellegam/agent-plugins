# Publish to a GitHub pull request

Use this route when the user asks to put the tour on the PR. It uses the
authenticated `gh` CLI and the PR artifact endpoint on GitHub.com. The caller
needs write access to pull requests in the target repository.

1. Publish only to the same PR whose diff was used. Record the full head SHA
   before exporting the diff and confirm it is unchanged after export. Use
   that SHA for the tour's `headSha` and the publish command after build and
   visual QA.
2. Write a short Markdown walkthrough from the validated tour. Carry over its
   narrative and link the relevant changed lines at the source commit. Publish
   the summary by default and deliver the interactive HTML as a local file.
   Use the same script with the built `tour.html` when the user requests the
   embedded version and verify that it renders and responds in GitHub's Preview.

   ```bash
   bash "<skill-base>/scripts/publish-pr.sh" "$PR_URL" "$SOURCE_HEAD" "$ARTIFACT_FILE"
   ```

3. Open the artifact URL the script returns and check what a reviewer can see.
   Return that URL and the local tour. If the HTML preview fails, publish the
   Markdown walkthrough as well. If the PR head has moved, rebuild for the new
   revision before retrying.

GitHub versions **Code Tour Summary** (Markdown) and **Code Tour** (HTML)
separately for the same publisher. GitHub's preview can struggle with large
bundles and does not guarantee the same interactions as an offline browser.
Reviewers enable **Pull Request Artifacts** under their GitHub account’s
**Feature preview** to see it in the PR.

[GitHub publishing guide](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/adding-artifacts-to-a-pull-request)
