# Tailscale host access

Use the same tailnet on the controller and every host. Initially allow SSH
only from your administrator address, verify host keys and keep the provider
console available. `make enroll` uses that restricted public SSH bootstrap.
Set a short-lived `TAILSCALE_AUTH_KEY` via the controller environment or run
`sudo tailscale up --accept-dns=false` interactively on each host. The enrollment
play prints the private device address and DNS name once connected. Record the
IPv4 address in your ignored inventory. Verify private SSH; then restrict the
public recovery rule. The subsequent deploy requires an enrolled matching node.

`make tailscale` configures Serve on each enrolled host to proxy private
HTTPS to localhost:80; it does not enable Funnel. Enable tailnet HTTPS
certificates and appropriate ACLs in your tailnet. MagicDNS names are
individual node identities, not a floating address. A certificate transparency
entry may expose the DNS name. Never commit your actual addresses or auth keys.
