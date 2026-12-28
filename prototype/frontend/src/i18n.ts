export type Lang = 'en' | 'mr'

type Dict = Record<string, string>

export const STR: Record<Lang, Dict> = {
  en: {
    appName: 'Feeder Flex',
    home: 'Home',
    houseId: 'House',
    simulatedHome: 'Simulated home',
    basicToday: 'Basic load today',
    basicWhat: 'Lights, fan, phone charging, fridge',
    basicOn: 'Your basic supply is on',
    basicLow: 'Basic supply is reduced right now',
    flexDelayed: 'A big appliance is being delayed',
    faultOn: 'Controller offline. Supply may be cut, the same for every home.',
    guarantee: 'Promise: at least 95% of basic power every day, when the feeder allows',
    guaranteeMet: 'Promise kept so far today',
    guaranteeNot: 'Below 95% so far today',
    balance: 'Your battery balance',
    balanceOf: 'of',
    bill: 'Bill estimate for this month',
    units: 'units',
    fee: 'Service fee',
    solarCredit: 'Solar credit',
    youPay: 'You pay',
    billNote: 'Fee is Rs 50 plus Rs 3.97 per unit. Needs virtual net metering and PM Surya Ghar support.',
    notices: 'Notices',
    none: 'No notices yet',
    pump: 'pump',
    geyser: 'geyser',
    AC: 'AC',
    n_delayed: 'Your {appliance} was delayed {minutes} minutes to keep the feeder within its limit.',
    n_basic_dip: 'Basic supply was reduced for {minutes} minutes. The daily promise is 95%.',
    n_fault: 'Controller offline. Supply may be cut, the same for every home.',
    limitNow: 'Your power limit right now',
    limitNote: 'Enough for lights, fan, phone and fridge. Heavy appliances wait until the limit lifts.',
    hubBillNote: 'FeederFlex adds nothing to your MSEDCL bill. It is paid by the e-rickshaw hub and the DISCOM.',
    n_restored: 'Controller is back. Normal service.',
    n_delaying: 'Your {appliance} is being delayed right now ({minutes} minutes so far) to keep the feeder within its limit.',
    n_floor_short: 'Yesterday you got {pct}% of your basic power, below the 95% promise. This is reported to the operator.',
    simNote: 'Simulated data. Not a real household.',
    lang: 'Language',
  },
  mr: {
    appName: 'फीडर फ्लेक्स',
    home: 'घर',
    houseId: 'घर क्र.',
    simulatedHome: 'सिम्युलेटेड घर',
    basicToday: 'आजचा मूलभूत वीजपुरवठा',
    basicWhat: 'दिवे, पंखा, मोबाइल चार्जिंग, फ्रीज',
    basicOn: 'तुमचा मूलभूत वीजपुरवठा सुरू आहे',
    basicLow: 'सध्या मूलभूत वीजपुरवठा कमी आहे',
    flexDelayed: 'एक मोठे उपकरण उशिरा चालवले जात आहे',
    faultOn: 'कंट्रोलर बंद आहे. पुरवठा खंडित होऊ शकतो, सर्व घरांसाठी सारखाच.',
    guarantee: 'हमी: फीडरला शक्य असेल तेव्हा दररोज किमान ९५% मूलभूत वीज',
    guaranteeMet: 'आजची हमी आतापर्यंत पाळली आहे',
    guaranteeNot: 'आज आतापर्यंत ९५% पेक्षा कमी',
    balance: 'तुमची बॅटरी शिल्लक',
    balanceOf: 'पैकी',
    bill: 'या महिन्याच्या बिलाचा अंदाज',
    units: 'युनिट',
    fee: 'सेवा शुल्क',
    solarCredit: 'सौर सवलत',
    youPay: 'तुम्ही द्यायची रक्कम',
    billNote: 'शुल्क ५० रुपये अधिक प्रति युनिट ३.९७ रुपये. यासाठी व्हर्च्युअल नेट मीटरिंग आणि पीएम सूर्य घर अनुदान लागेल.',
    notices: 'सूचना',
    none: 'अजून कोणतीही सूचना नाही',
    pump: 'पंप',
    geyser: 'गिझर',
    AC: 'एसी',
    n_delayed: 'फीडरची मर्यादा राखण्यासाठी तुमचा {appliance} {minutes} मिनिटे उशिरा चालू केला.',
    n_basic_dip: '{minutes} मिनिटे तुमचा मूलभूत वीजपुरवठा कमी होता. दररोजची हमी ९५% आहे.',
    n_fault: 'कंट्रोलर बंद आहे. पुरवठा खंडित होऊ शकतो, सर्व घरांसाठी सारखाच.',
    limitNow: 'तुमची सध्याची वीज मर्यादा',
    limitNote: 'दिवे, पंखा, मोबाइल आणि फ्रीजसाठी पुरेशी. मोठी उपकरणे मर्यादा उठेपर्यंत थांबतील.',
    hubBillNote: 'फीडर फ्लेक्समुळे तुमच्या महावितरण बिलात काहीही वाढ होत नाही. याचा खर्च ई-रिक्षा हब आणि वितरण कंपनी करतात.',
    n_restored: 'कंट्रोलर पुन्हा सुरू झाला. नेहमीप्रमाणे सेवा.',
    n_delaying: 'फीडरची मर्यादा राखण्यासाठी तुमचा {appliance} सध्या थांबवला आहे (आतापर्यंत {minutes} मिनिटे).',
    n_floor_short: 'काल तुम्हाला मूलभूत विजेचा {pct}% पुरवठा मिळाला, ९५% हमीपेक्षा कमी. हे ऑपरेटरला कळवले आहे.',
    simNote: 'ही सिम्युलेटेड माहिती आहे. खरे घर नाही.',
    lang: 'भाषा',
  },
}

export function t(lang: Lang, key: string, vars?: Record<string, string | number>): string {
  let s = STR[lang][key] ?? STR.en[key] ?? key
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, String(v))
  return s
}

export function num(lang: Lang, v: number, digits = 0): string {
  return v.toLocaleString(lang === 'mr' ? 'mr-IN' : 'en-IN', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
}
