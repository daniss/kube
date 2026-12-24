# __APP__

Edit site/index.html or replace the Dockerfile and .dockerignore. Listen on
0.0.0.0:__PORT__ and serve HTTP 200 at /. The shared Gateway strips __PATH__.
Use relative asset URLs or configure the public base path as __PATH__/.

Push to main to build, smoke-test and deploy. The first push seeds
cluster-gitops/apps/__APP__/manifest.yaml from .github/initial.yaml. Edit the
GitOps copy for subsequent configuration changes. CI only updates its image.
Keep credentials out of source, image layers and manifests.
