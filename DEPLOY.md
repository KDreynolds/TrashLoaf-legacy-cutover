# Hosting ProvePatch

The public directory contains the entire site including a downloadable source release. The Python runner stays on the visitor’s machine. No API server, database, account system or tracking scripts are needed. The viewer reads files in browser memory. Serve only the five generated public files. The release zip includes source and synthetic test data.

## Existing HTTPS site on a droplet

Choose an unused subdirectory under the web server’s actual document root. Confirm the server serves static files there and resolves index.html. Confirm the SSH host key through your usual trusted process. The SSH user needs write access to that parent directory and Python 3.10+ on the droplet. The script uses the SSH config on the machine running it. No package installation or service restart occurs.

From the release root with the supplied public directory, substitute the actual SSH alias, path and matching public URL in this example.

```sh
python3 publish.py my-droplet /var/www/example.org/public/provepatch https://example.org/provepatch/
```

When starting with the source-only download, first run `python3 build_site.py`. The publisher checks the local manifest, refuses any existing destination, copies only the five named files, then checks the HTTPS responses byte for byte. It never modifies server configuration. An existing directory, absent parent, unknown host key or insufficient permissions will stop publication. For custom ports use an SSH config alias. If HTTPS verification fails after upload, the files remain in place. Check the URL, caching and web server configuration and retry with --verify-only appended. A CDN that rewrites content will fail byte comparison.

To roll back a first install, move only the newly created directory outside the web root to an unused private backup location. For future releases stage a fresh directory and switch the server’s document root using its normal release procedure.

## Dedicated domain

If the server already uses Caddy, the following is an example additional site block for a new hostname with DNS already pointing at the droplet. Preserve existing sites. Replace the example hostname and path. Validate the combined configuration before reloading.

```
provepatch.example.org {
    root * /srv/provepatch
    file_server
}
```

For an existing Nginx HTTPS server, map an unused subdirectory under the configured root or add this location to the appropriate existing server block if the site uses a catch-all application proxy. Substitute the real path. Check the configuration before reloading.

```nginx
location ^~ /provepatch/ {
    alias /srv/provepatch/;
    index index.html;
}
```

These are alternatives. Use the existing server. A new hosting setup requires the actual DNS and server details. Never serve the whole project root.
