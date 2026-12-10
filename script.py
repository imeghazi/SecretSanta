#!/usr/bin/python

import argparse
import random as rand
import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import getpass


def participantCount(value):
    """Validate the number of participants given on the command line"""
    try:
        nb = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("'" + value + "' is not an integer")
    if nb < 2:
        raise argparse.ArgumentTypeError("at least 2 participants are required")
    return nb


def parseArgs():
    """Parse the command line arguments"""
    parser = argparse.ArgumentParser(
        description="Secret Santa: randomly assign a gift recipient to each "
                    "participant and notify everyone by email (Gmail SMTP).")
    parser.add_argument("nbPers", type=participantCount, metavar="N",
                        help="number of participants (at least 2)")
    parser.add_argument("-s", "--sender", default="xxxx.xxxx@mail.com",
                        help="email address used to send the emails "
                             "(default: %(default)s)")
    return parser.parse_args()


def getPers(nbPers, participant):
    """Collect the participants' information"""
    for i in range(nbPers):
        dict = {'nb': None, 'name': None, 'mail': None,
                'giftTo': None, 'chose': False, 'lastgiftTo': None}
        name = input("Name of participant " + str(i+1) + ": ")
        mail = input("Email address: ")
        lastgiftTo = input("Name of last year's recipient: ")
        dict['nb'] = i
        dict['name'] = name
        dict['mail'] = mail
        dict['lastgiftTo'] = lastgiftTo
        participant.append(dict)


def choosePers(participant):
    """Assign recipients"""
    nbNotAttrib = 0
    for i in range(len(participant)):  # For every participant

        if i == len(participant)-1:  # Condition to avoid cycles of size < n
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


def sendMails(participant, sender):

    port = 465  # For SSL
    smtp_server = "smtp.gmail.com"
    sender_email = sender
    password = getpass.getpass("Enter the sender email's password: ")

    for i in range(len(participant)):
        message = MIMEMultipart("alternative")
        message["Subject"] = "!"  # Enter the email subject here
        message["From"] = sender_email
        receiver_email = participant[i].get('mail')
        message["To"] = receiver_email

        text = ""  # Enter the text here, use "participant[i].get('giftTo')" to insert the recipient's name
        part = MIMEText(text, "plain")

        message.attach(part)

        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(smtp_server, port, context=context) as server:
            try:
                server.login(sender_email, password)
                server.sendmail(sender_email, receiver_email,
                                message.as_string().encode('utf-8'))
                print('Email successfully sent to ' + receiver_email)
            except smtplib.SMTPException:
                print('Error while sending to ' + receiver_email)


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

    rand.seed()
    nbPers = args.nbPers
    participant = []

    print("Collecting participants' information...")
    getPers(nbPers, participant)
    print("Information complete.")
    print("Assigning recipients...")
    valid = choosePers(participant)
    while (not valid):
        for i in range(len(participant)):
            participant[i]['chose'] = False
            participant[i]['giftTo'] = None
        valid = choosePers(participant)

    print("Assignment successful.")
    print("Sending emails...")
    sendMails(participant, args.sender)  # Sending settings are configured for Gmail
    print("Emails sent successfully.")
    print("End of program.")
