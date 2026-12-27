# Publish the static demo

For the private upload service see [Studio](STUDIO.md).

The static demo is ready to serve from `docs/`. It uses relative asset URLs. The Python CLI is for a local terminal. There are no upload endpoints, Workers, secrets, databases or tunnels to configure.

## Cloudflare Pages

1. In Workers & Pages, create a Pages project and connect the GitHub repository `michaelxu-dev/ReelRinse`. Select just this repository when granting access.
2. Use the settings below, then save and deploy. The assets in Git are ready to publish.
3. Open the assigned Pages URL on a phone. Play the video, drag across SAMPLE, switch languages and check the source download. Set a custom hostname only after the preview works.

| Setting | Value |
| --- | --- |
| Production branch | `main` |
| Framework preset | None |
| Root directory | Repository root |
| Build command | `exit 0` |
| Output directory | `docs` |

See Cloudflare's [static HTML guide](https://developers.cloudflare.com/pages/framework-guides/deploy-anything/) and [Pages limits](https://developers.cloudflare.com/pages/platform/limits/). Keep new demo files below the per-file upload limit. To make Cloudflare the primary site later, update the links in the two READMEs and the repository homepage.

## GitHub Pages

Under Settings → Pages choose Deploy from a branch, `main` and `/docs`. The empty `.nojekyll` file keeps the static assets intact.
