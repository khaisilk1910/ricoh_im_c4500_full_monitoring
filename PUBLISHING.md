# Upload the repository to GitHub

Target: https://github.com/khaisilk1910/ricoh_im_c4500_full_monitoring

The GitHub repository currently contains an earlier 0.1.7 version; this package replaces it with 0.2.0 while preserving the Home Assistant integration domain `ricoh_im4500`.

## Using the GitHub website

1. Download the **GitHub source ZIP** and **extract it** on your computer.
2. Open the target repository on GitHub, branch **main**.
3. Upload the extracted **contents** to the repository root, including hidden `.github/` and `.gitignore` files. GitHub's web uploader may not replace old files cleanly; the Git method below is recommended for a large upgrade.
4. In GitHub repository settings, ensure the repository is **Public**, **Issues** are enabled, and add description/topics.
5. Check **Actions**. After the checks pass and live installation is verified, create a GitHub Release tagged `v0.2.0`.

## Using Git (recommended)

```bash
git clone https://github.com/khaisilk1910/ricoh_im_c4500_full_monitoring.git
cd ricoh_im_c4500_full_monitoring
# Extract the ZIP file contents to this directory, overwriting existing files.
git add -A
git commit -m "Release v0.2.0 with Lovelace UI, toner and faults"
git push origin main
```

Then, after testing on Home Assistant:

```bash
git tag v0.2.0
git push origin v0.2.0
```

On GitHub choose **Releases → Draft a new release → tag v0.2.0 → Publish release**.

## Quick install links

- [Marketplace: open repository](https://my.home-assistant.io/redirect/marketplace_repository/?owner=khaisilk1910&repository=ricoh_im_c4500_full_monitoring&category=integration)
- [HACS (older HA): open repository](https://my.home-assistant.io/redirect/hacs_repository/?owner=khaisilk1910&repository=ricoh_im_c4500_full_monitoring&category=integration)
- [Add device (only after installing integration)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ricoh_im4500)

These links do not automatically publish or install a GitHub repository. If it is not in the public catalog, users can add this as a custom repository from its GitHub URL.
