# Connect through an SSH jump host
## Scenario
The company has a `high-performance server` reachable only from its internal network.

Some `lower-performance servers` on the internal network have **public IP addresses** and **can reach the high-performance server**.

**I want to reach the high-performance server from home.**
## Connect through the jump host
OpenSSH `ProxyJump` forwards the connection through a jump host.

Check the SSH version first.

```sh
ssh -V
```

ProxyJump requires version 7.3 or later.
```
ssh USERNAME_TARGET@IP_TARGET -p PORT_TARGET -J USERNAME_JUMPER@IP_JUMPER:PORT_JUMPER
```
Example
```
ssh private_server@1.1.1.1 -p 2222 -J jumper@2.2.2.2:22
```
`private_server` and `1.1.1.1` are the username and IP address of the internal server, which the jump host can reach.

`jumper` and `2.2.2.2` are the username and IP address of the jump host, which you can reach directly.

`2222` is the target server's SSH port. `22` is the jump host's SSH port.

After you run the ssh command, enter the JUMPER password and then the TARGET password.

To avoid entering two passwords, **configure public-key authentication on both machines**.

## Configure public-key authentication

### Update the server's sshd configuration
Append these lines to `/etc/ssh/sshd_config` on the **server you will SSH into**.

```sh
PasswordAuthentication yes
RSAAuthentication yes
PubkeyAuthentication yes
```

### Add your public key to the server's authorized keys
Your public key is in `~/.ssh/id_rsa.pub`. It is one line of text that looks like this.
![1659337630314](https://user-images.githubusercontent.com/31315527/182092050-b47dfca4-1aad-489f-82c6-27bb19ca0fe1.png)


Append that line to `~/.ssh/authorized_keys` on the **server you will SSH into**.
![1659337822700](https://user-images.githubusercontent.com/31315527/182092566-047abe0f-777e-473f-af24-d0289b8c138a.png)

### Test the connection
Install your public key on both the jump host and the internal server.

Run the command, replacing the example values with your own.

```
ssh USERNAME_TARGET@IP_TARGET -p PORT_TARGET -J USERNAME_JUMPER@IP_JUMPER:PORT_JUMPER
```

If SSH connects, the setup works.

![1659338349404](https://user-images.githubusercontent.com/31315527/182094146-26897716-59e3-41ff-ba9d-1e8519343ea5.png)







