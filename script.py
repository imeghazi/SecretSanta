#!/usr/bin/python

import argparse
import random as rand
import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import getpass
import logging
import socket

log = logging.getLogger("secretsanta")


def participantCount(value):
    """Validate the number of participants given on the command line"""
    try:
        nb = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("'" + value + "' is not an integer")
    if nb < 2:
        raise argparse.ArgumentTypeError("at least 2 participants are required")
    return nb


def portNumber(value):
    """Validate the SMTP port given on the command line"""
    try:
        port = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("'" + value + "' is not an integer")
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return port


def parseArgs():
    """Parse the command line arguments"""
    parser = argparse.ArgumentParser(
        description="Secret Santa: randomly assign a gift recipient to each "
                    "participant and notify everyone by email.")
    parser.add_argument("nbPers", type=participantCount, metavar="N",
                        help="number of participants (at least 2)")
    parser.add_argument("-s", "--sender", default="xxxx.xxxx@mail.com",
                        help="email address used to send the emails "
                             "(default: %(default)s)")
    parser.add_argument("-u", "--user",
                        help="username used to log in to the SMTP server "
                             "(default: the sender address)")
    parser.add_argument("--smtp-server", default="smtp.gmail.com",
                        help="SMTP server used to send the emails "
                             "(default: %(default)s)")
    parser.add_argument("--port", type=portNumber,
                        help="SMTP server port (default: 587 with --starttls, "
                             "465 otherwise)")
    parser.add_argument("--starttls", action="store_true",
                        help="connect in plain text then upgrade with "
                             "STARTTLS (usually port 587) instead of using "
                             "SSL from the start (usually port 465)")
    parser.add_argument("-l", "--last-year", action="store_true",
                        help="ask for each participant's recipient from last "
                             "year, so nobody gets the same person twice in "
                             "a row")
    parser.add_argument("-p", "--placeholder", default="{name}",
                        help="word in the email text that is replaced by the "
                             "name of the person to give a gift to "
                             "(default: %(default)s)")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="show detailed logs and the full SMTP exchange "
                             "with the server (WARNING: the SMTP exchange "
                             "includes your password, base64-encoded)")
    args = parser.parse_args()
    if args.port is None:
        args.port = 587 if args.starttls else 465
    return args


def getMessage(placeholder):
    """Ask for the email subject and text"""
    subject = input("Email subject (default: Secret Santa): ") or "Secret Santa"
    while True:
        print("Type the email text, using " + placeholder + " where the name "
              "of the person to give a gift to should appear.")
        print("Finish with a line containing only a dot (.)")
        lines = []
        while True:
            line = input()
            if line == ".":
                break
            lines.append(line)
        text = "\n".join(lines)
        if placeholder in text:
            return subject, text
        print("The text does not contain " + placeholder + ", nobody would "
              "know who to give a gift to. Please type it again.")


def getPers(nbPers, participant, lastYear=False):
    """Collect the participants' information"""
    for i in range(nbPers):
        dict = {'nb': None, 'name': None, 'mail': None,
                'giftTo': None, 'chose': False, 'lastgiftTo': None}
        name = input("Name of participant " + str(i+1) + ": ")
        mail = input("Email address: ")
        lastgiftTo = None
        if lastYear:
            lastgiftTo = input("Name of last year's recipient: ")
        dict['nb'] = i
        dict['name'] = name
        dict['mail'] = mail
        dict['lastgiftTo'] = lastgiftTo
        participant.append(dict)


def choosePers(participant):
    """Assign recipients"""
    nbNotAttrib = 0
    for i in range(len(participant)):

        if i == len(participant)-1:
            for j in range(len(participant)):
                if not participant[j].get('chose') and participant[j].get('giftTo') is None:
                    nbNotAttrib += 1
            if nbNotAttrib == 1:
                print('Invalid assignment: retrying')
                return False

        print("Assigning recipient for " + participant[i].get('name'))

        tmp = rand.choice(participant)
        while (tmp.get('chose') or tmp.get('nb') == i or participant[i].get('lastgiftTo') == tmp.get('name')):
            tmp = rand.choice(participant)
        tmp['chose'] = True
        participant[i]['giftTo'] = tmp.get('name')
    return True


def sendMails(participant, sender, smtp_server, port, starttls, subject,
              text, placeholder, user=None):

    sender_email = sender
    user = user or sender_email
    password = getpass.getpass("Enter the sender email's password: ")
    log.debug("Password length: %d characters", len(password))
    if password != password.strip():
        log.warning("The password starts or ends with whitespace, "
                    "possibly added when pasting")
    if any(not c.isprintable() for c in password):
        log.warning("The password contains invisible control characters "
                    "(e.g. terminal paste markers), possibly added when "
                    "pasting")
    failures = 0

    for i in range(len(participant)):
        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = sender_email
        receiver_email = participant[i].get('mail')
        message["To"] = receiver_email

        part = MIMEText(text.replace(placeholder, participant[i].get('giftTo')),
                        "plain", "utf-8")

        message.attach(part)

        context = ssl.create_default_context()
        mode = "STARTTLS" if starttls else "SSL"
        log.info("Sending to %s via %s:%d (%s)", receiver_email, smtp_server,
                 port, mode)
        try:
            log.debug("Connecting to %s:%d...", smtp_server, port)
            if starttls:
                server = smtplib.SMTP(smtp_server, port, timeout=30)
            else:
                server = smtplib.SMTP_SSL(smtp_server, port, context=context,
                                          timeout=30)
            with server:
                if log.isEnabledFor(logging.DEBUG):
                    server.set_debuglevel(1)
                if starttls:
                    log.debug("Starting TLS...")
                    server.starttls(context=context)
                log.debug("Logging in as %s...", user)
                server.login(user, password)
                log.debug("Sending message...")
                server.sendmail(sender_email, receiver_email,
                                message.as_string().encode('utf-8'))
            log.info("Email successfully sent to %s", receiver_email)
        except smtplib.SMTPAuthenticationError as e:
            failures += 1
            log.error("Authentication failed for %s: %s %s", user,
                      e.smtp_code, e.smtp_error.decode(errors="replace"))
            log.error("Hint: check the password; many providers (Gmail, "
                      "Outlook...) require an app password")
        except smtplib.SMTPRecipientsRefused as e:
            failures += 1
            log.error("Recipient %s refused by the server: %s",
                      receiver_email, e.recipients)
        except smtplib.SMTPException as e:
            failures += 1
            log.error("SMTP error while sending to %s: %s: %s",
                      receiver_email, type(e).__name__, e)
        except ssl.SSLError as e:
            failures += 1
            log.error("SSL error while connecting to %s:%d: %s", smtp_server,
                      port, e)
            if not starttls:
                log.error("Hint: this server may expect STARTTLS, try "
                          "--starttls (usually with port 587)")
        except socket.gaierror as e:
            failures += 1
            log.error("Cannot resolve SMTP server '%s': %s", smtp_server, e)
        except (socket.timeout, TimeoutError):
            failures += 1
            log.error("Timed out talking to %s:%d", smtp_server, port)
            if starttls:
                log.error("Hint: this port may expect SSL from the start, "
                          "try without --starttls (usually port 465)")
        except OSError as e:
            failures += 1
            log.error("Network error while connecting to %s:%d: %s: %s",
                      smtp_server, port, type(e).__name__, e)
    return failures


# ################################## TEST ##################################

def testAttribution():

    participant = []

    nbtest = 1000000

    dict0 = {'nb': 0, 'name': 'Imran', 'mail': 'yes',
             'giftTo': None, 'chose': False}
    dict1 = {'nb': 1, 'name': 'Melou', 'mail': 'yes',
             'giftTo': None, 'chose': False}
    dict2 = {'nb': 2, 'name': 'Arthur', 'mail': 'yes',
             'giftTo': None, 'chose': False}
    dict3 = {'nb': 3, 'name': 'Joss', 'mail': 'yes',
             'giftTo': None, 'chose': False}
    dict4 = {'nb': 4, 'name': 'Joce', 'mail': 'yes',
             'giftTo': None, 'chose': False}
    dict5 = {'nb': 5, 'name': 'Lea', 'mail': 'yes',
             'giftTo': None, 'chose': False}
    dict6 = {'nb': 6, 'name': 'Yo', 'mail': 'yes',
             'giftTo': None, 'chose': False}
    dict7 = {'nb': 7, 'name': 'Christian', 'mail': 'yes',
             'giftTo': None, 'chose': False}

    participant.append(dict0)
    participant.append(dict1)
    participant.append(dict2)
    participant.append(dict3)
    participant.append(dict4)
    participant.append(dict5)
    participant.append(dict6)
    participant.append(dict7)

    rand.seed()

    nbfailAttrib = 0
    nbfailDuplicate = 0

    for i in range(nbtest):
        occur = [0, 0, 0, 0, 0, 0, 0, 0]
        valid = choosePers(participant)
        while (not valid):
            for i in range(len(participant)):
                participant[i]['chose'] = False
                participant[i]['giftTo'] = None
            valid = choosePers(participant)

        for j in range(len(participant)):
            if participant[j].get('name') == participant[j].get('giftTo'):
                nbfailAttrib += 1
        for j in range(len(participant)):
            if participant[j].get('giftTo') == 'Imran':
                occur[0] += 1
            elif participant[j].get('giftTo') == 'Melou':
                occur[1] += 1
            elif participant[j].get('giftTo') == 'Arthur':
                occur[2] += 1
            elif participant[j].get('giftTo') == 'Joss':
                occur[3] += 1
            elif participant[j].get('giftTo') == 'Joce':
                occur[4] += 1
            elif participant[j].get('giftTo') == 'Yo':
                occur[5] += 1
            elif participant[j].get('giftTo') == 'Lea':
                occur[6] += 1
            elif participant[j].get('giftTo') == 'Christian':
                occur[7] += 1
            else:
                nbfailDuplicate += 1
        for j in range(len(occur)):
            if occur[j] > 1:
                nbfailDuplicate += 1
                break

        for i in range(len(participant)):
            participant[i]['chose'] = False
            participant[i]['giftTo'] = None

    print('fail = ' + str(nbfailAttrib/nbtest) + "%")
    print('duplicate = ' + str(nbfailDuplicate/nbtest) + "%")


if __name__ == "__main__":

    args = parseArgs()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")

    rand.seed()
    nbPers = args.nbPers
    participant = []

    print("Collecting participants' information...")
    getPers(nbPers, participant, args.last_year)
    print("Information complete.")
    print("Assigning recipients...")
    valid = choosePers(participant)
    while (not valid):
        for i in range(len(participant)):
            participant[i]['chose'] = False
            participant[i]['giftTo'] = None
        valid = choosePers(participant)

    print("Assignment successful.")
    subject, text = getMessage(args.placeholder)
    print("Sending emails...")
    failures = sendMails(participant, args.sender, args.smtp_server, args.port,
                         args.starttls, subject, text, args.placeholder,
                         args.user)
    if failures:
        print(str(failures) + " of " + str(len(participant)) +
              " emails could not be sent.")
        print("End of program.")
        raise SystemExit(1)
    print("Emails sent successfully.")
    print("End of program.")
