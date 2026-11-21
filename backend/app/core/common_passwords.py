"""
PRISM Common Password Blacklist
Contains ~200 widely used and easily compromised passwords for policy enforcement.
All entries are stored lowercase.
"""

COMMON_PASSWORDS = {
    "password", "password123", "123456789012", "1234567890123", "adminadmin12", "administrator",
    "welcome12345", "qwertyuiop12", "iloveyou1234", "sunshine1234", "princess1234", "football1234",
    "monkey123456", "charlie12345", "donald123456", "trustno11234", "dragon123456", "master123456",
    "michael12345", "jessica12345", "shadow123456", "ashley123456", "bailey123456", "superman1234",
    "password1234", "passphrase12", "changeme1234", "defaultpassword", "correcthorsebattery",
    "letmein12345", "whatever1234", "baseball1234", "testing12345", "starwars1234", "liverpool123",
    "arsenal12345", "chelsea12345", "barcelona123", "juventus1234", "freedom12345", "secret123456",
    "access123456", "login1234567", "system123456", "security1234", "database1234", "service12345",
    "corporate123", "enterprise12", "financial123", "banking12345", "surveillance1", "compliance12",
    "investigator1", "amlplatform12", "fraudmonitor1", "prismplatform", "prismsecurity", "qazwsxedcrfv",
    "1q2w3e4r5t6y", "zaq12wsxcde3", "098765432109", "111111111111", "000000000000", "123123123123",
    "abcabcabcabc", "qwerty123456", "zxcvbnmasdfg", "asdfghjkl123", "poiuylkjh123", "mnbvcxzasdfg",
    "hunter212345", "keyboard1234", "computer1234", "internet1234", "network12345", "server123456",
    "development1", "production12", "analytics123", "intelligence", "operations12", "management12",
    "supervisor12", "administrator1", "tempuser1234", "testuser1234", "demouser1234", "sampleuser12",
    "client123456", "customer1234", "accountant12", "auditor12345", "controller12", "treasury1234",
    "executive123", "director1234", "officer12345", "employee1234", "contractor12", "consultant12",
    "january12345", "february1234", "marchmarch12", "aprilapril12", "maymaymay123", "junejune1234",
    "julyjuly1234", "august123456", "september123", "october12345", "november1234", "december1234",
    "spring123456", "summer123456", "autumn123456", "winter123456", "mondaymonday", "tuesday12345",
    "wednesday123", "thursday1234", "fridayfriday", "saturdaysat1", "sundaysunday", "holiday12345",
    "christmas123", "newyear12345", "birthday1234", "anniversary1", "celebration1", "congratulate",
    "coffeecoffee", "sandwich1234", "chocolate123", "pizza1234567", "hamburger123", "restaurant12",
    "supersecret1", "verysecret12", "topsecret123", "classified12", "confidential", "restricted12",
    "privateaccess", "authorized12", "verification", "authentication", "authorization", "credential12",
    "certificate1", "cryptography", "encryption12", "decryption12", "hashpassword", "saltpassword",
    "keymanager12", "tokenservice", "sessiontoken", "refreshtoken", "accesstoken1", "bearerauth12",
    "userpassword", "accountpass1", "clientsecret", "apikey123456", "webappsecret", "apigateway12",
    "microservice", "infrastructure", "cloudplatform", "kubernetes12", "dockerdocker", "container12",
    "databaseman1", "sqlserver123", "postgres1234", "mysqlmysql12", "mongodb12345", "rediscluster",
    "elasticsearc", "logstash1234", "kibanapanel1", "grafanaadmin", "prometheus12", "monitoring12",
    "alertmanager", "incidentdesk", "caseservice1", "investigation", "sarreporting", "strgeneration",
    "fiucompliance", "regulator123", "auditortrail", "forensics123", "financialc12", "transact1234",
    "paymentgate1", "wiretransfer", "clearinghous", "settlement12", "swiftnetwork", "fedwire12345",
    "achpayment12", "cardnetwork1", "visamaster12", "amexdiscover", "chargeback12", "reversal1234"
}
