import imaplib, sys
m = imaplib.IMAP4_SSL("imap.gmail.com", 993)
m.login(sys.argv[1], sys.argv[2])
print(m.select("INBOX"))
m.logout()
