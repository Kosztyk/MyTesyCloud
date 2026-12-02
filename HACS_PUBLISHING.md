# Publishing MyTESY Cloud releases

MyTESY Cloud Convector is in the default HACS catalog. Routine integration updates are published from this repository.

1. Update `custom_components/mytesy/manifest.json`, the README, the changelog and the `RELEASE_NOTES_<version>.md` file and `RELEASE_VERSION` in `.github/workflows/release.yml`. If the panel’s JavaScript changes, update its versioned asset URLs and custom element registration together so Home Assistant loads the new frontend.
2. Run the package, Python and browser checks described in [VALIDATION.md](VALIDATION.md). Record the APK build or hardware model and firmware for any new compatibility claims.
3. Push the release changes to `main`. **Validate MyTESY Cloud** checks the package, HACS integration metadata and Hassfest. Open the run for the release commit to see each result. [Validation workflow](https://github.com/Kosztyk/MyTesyCloud/actions/workflows/validate.yml)
4. After validation succeeds, **Publish MyTESY Cloud validated releases** publishes the release at the validated commit with its release notes. Check that the tag, manifest and GitHub release show the same version. [Release workflow](https://github.com/Kosztyk/MyTesyCloud/actions/workflows/release.yml) · [Releases](https://github.com/Kosztyk/MyTesyCloud/releases)
