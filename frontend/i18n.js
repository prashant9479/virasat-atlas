/* Interface language switch: English, हिन्दी, ગુજરાતી.
   Only the interface is translated (menus, buttons, headings, tour). Site descriptions, notes and claims stay as stored.
   Strings are matched by their exact English text, so pages need no extra markup. The Preserve researcher
   workflow stays in English. These translations were written without a native-speaker review: please check them. */
(function () {
  var KEY = 'virasat.lang';
  var T = {
    hi: {
      'Stepwell': 'बावड़ी', 'Temple': 'मंदिर', 'Mosque': 'मस्जिद', 'Fort': 'किला', 'Palace': 'महल', 'Living craft': 'जीवित शिल्प',
      'Harappan site': 'हड़प्पा स्थल', 'Mausoleum': 'मकबरा', 'Memorial': 'स्मारक', 'Field entry, no site yet': 'क्षेत्र प्रविष्टि, अभी कोई स्थल नहीं',
      'Help build a 3D model': '3D मॉडल बनाने में मदद करें', 'Add your photos': 'अपनी फ़ोटो जोड़ें', 'Send photos': 'फ़ोटो भेजें',
      'Your name': 'आपका नाम', 'Then and now': 'तब और अब',
      'Explore heritage (360°)': 'धरोहर देखें (360°)', '360° View': '360° दृश्य', 'Street Walk': 'गली में चलें',
      'Back to monument': 'स्मारक पर वापस', 'Fullscreen': 'पूरी स्क्रीन',
      'Aerial 3D': 'ऊपर से 3D',
      '360° Tours': '360° दौरे', 'Explore in 360°': '360° में देखें', 'Fly in Google Earth': 'गूगल अर्थ में उड़ें',
      'Map': 'नक्शा', 'Ask': 'पूछें', 'Identify': 'पहचानें', 'Connections': 'संबंध', 'Preserve': 'संरक्षण',
      'Demo guide': 'डेमो गाइड', 'Take the tour': 'टूर शुरू करें', 'Menu': 'मेनू', 'Language': 'भाषा',
      'Region': 'क्षेत्र', "Field notes from Gujarat's heritage, placed on the map.": 'गुजरात की विरासत के क्षेत्र-नोट्स, नक्शे पर।',
      'sites': 'स्थल', 'field entries': 'क्षेत्र प्रविष्टियाँ', 'languages': 'भाषाएँ',
      'Add field entry': 'क्षेत्र प्रविष्टि जोड़ें', 'Digitise document': 'दस्तावेज़ डिजिटल करें',
      'Filters': 'फ़िल्टर', 'Site type': 'स्थल का प्रकार', 'Era': 'काल', 'Theme': 'विषय',
      'UNESCO World Heritage only': 'केवल यूनेस्को विश्व धरोहर', 'Clear filters': 'फ़िल्टर हटाएँ',
      'Build a trail': 'यात्रा-पथ बनाएँ', 'Any theme': 'कोई भी विषय', 'Stops': 'पड़ाव',
      'Start from my location': 'मेरे स्थान से शुरू करें', 'Build trail': 'पथ बनाएँ', 'Sites on the map': 'नक्शे पर स्थल',
      'Legend': 'संकेत', 'Gold ring: UNESCO World Heritage': 'सुनहरा घेरा: यूनेस्को विश्व धरोहर',
      'All centuries': 'सभी सदियाँ', 'Reset': 'रीसेट', 'Cancel': 'रद्द करें', 'Title': 'शीर्षक', 'Notes': 'टिप्पणियाँ',
      'Save entry': 'प्रविष्टि सहेजें', 'Close': 'बंद करें', 'Remove': 'हटाएँ', 'Author': 'लेखक', 'Site': 'स्थल',
      'State': 'राज्य', 'Kind': 'प्रकार', 'Journal': 'डायरी', 'Photo': 'फ़ोटो', 'Document': 'दस्तावेज़',
      'Folklore': 'लोककथा', 'Location': 'स्थान',
      'Add a field entry here': 'यहाँ क्षेत्र प्रविष्टि जोड़ें', 'Translate to English': 'अंग्रेज़ी में अनुवाद करें',
      'Listen': 'सुनें', 'Stop reading': 'पढ़ना रोकें', 'Reconstruction from photos': 'फ़ोटो से पुनर्निर्माण',
      'View in 3D and walk inside': '3D में देखें और अंदर चलें', 'View an illustrative 3D model': 'उदाहरण 3D मॉडल देखें', 'View the real 3D scan': 'असली 3D स्कैन देखें',
      'Field entries': 'क्षेत्र प्रविष्टियाँ', 'Local tradition': 'स्थानीय परंपरा', 'UNESCO World Heritage': 'यूनेस्को विश्व धरोहर',
      'Back to map and search': 'नक्शे और खोज पर वापस', 'Back to the map': 'नक्शे पर वापस',
      'Ask the archive': 'संग्रह से पूछें', 'Your question': 'आपका प्रश्न', 'Try:': 'आज़माएँ:', 'Sources': 'स्रोत',
      "Answers come only from the archive's reviewed claims, site records and field entries, and every sentence cites its source. If the archive does not say, it tells you so. Ask in English, हिन्दी or ગુજરાતી.":
        'उत्तर केवल संग्रह के जाँचे गए दावों, स्थल अभिलेखों और क्षेत्र प्रविष्टियों से आते हैं, और हर वाक्य अपना स्रोत बताता है। संग्रह में जवाब न हो तो वह यही बताता है। अंग्रेज़ी, हिन्दी या ગુજરાતી में पूछें।',
      'Identify a monument from a photo': 'फ़ोटो से स्मारक पहचानें', 'Open this site': 'यह स्थल खोलें', 'Open on the map': 'नक्शे पर खोलें',
      'View in 3D': '3D में देखें',
      'Upload a photograph of a heritage site. AI checks which of the archive\'s sites it shows, and says "not sure" rather than guessing.':
        'किसी धरोहर स्थल की फ़ोटो अपलोड करें। AI जाँचता है कि यह संग्रह के किस स्थल की है, और अंदाज़ा लगाने के बजाय "पक्का नहीं" कहता है।',
      'Knowledge graph': 'ज्ञान-ग्राफ़', 'All India': 'पूरा भारत', 'Nearby sites': 'आस-पास के स्थल', 'Reviewed claims': 'जाँचे गए दावे',
      'Themes': 'विषय', 'Loading the graph…': 'ग्राफ़ लोड हो रहा है…', 'Select a node': 'एक नोड चुनें', 'Period': 'काल', 'Type': 'प्रकार',
      'Claim': 'दावा', 'Site record': 'स्थल अभिलेख', 'Approved claim': 'स्वीकृत दावा', 'Computed from coordinates': 'निर्देशांकों से गणना की गई',
      "How the archive's sites connect through periods, types, states, themes and reviewed claims. Every line says what kind of evidence it rests on.":
        'संग्रह के स्थल कालों, प्रकारों, राज्यों, विषयों और जाँचे गए दावों से कैसे जुड़े हैं। हर रेखा बताती है कि वह किस प्रकार के प्रमाण पर टिकी है।',
      'Approved evidence': 'स्वीकृत प्रमाण', 'Find on map': 'नक्शे पर खोजें', 'Locate in 3D': '3D में खोजें',
      'Download permitted original': 'अनुमत मूल प्रति डाउनलोड करें', 'Loading evidence…': 'प्रमाण लोड हो रहे हैं…',
      'Start the 90-second tour (auto-play)': '90 सेकंड का टूर शुरू करें (ऑटो-प्ले)',
      'Path 1: See it in 3D': 'रास्ता 1: 3D में देखें', 'Path 2: Read and translate documents': 'रास्ता 2: दस्तावेज़ पढ़ें और अनुवाद करें',
      'Path 3: Explore the map and connections': 'रास्ता 3: नक्शा और संबंध देखें', 'Open Preserve': 'संरक्षण खोलें',
      'Ask a question': 'प्रश्न पूछें', 'Open Connections': 'संबंध खोलें', 'Identify a photo': 'फ़ोटो पहचानें',
      'Search Rani ki Vav': 'रानी की वाव खोजें', 'Walk Old Ahmedabad': 'पुराने अहमदाबाद में चलें',
      'How to read the labels': 'लेबल कैसे पढ़ें', 'AI reading': 'AI द्वारा पढ़ा गया', 'Machine translation': 'मशीनी अनुवाद', 'Generated': 'बनाया गया',
      'Next': 'आगे', 'Back': 'पीछे', 'Stop': 'रोकें', 'Finish': 'समाप्त', 'Auto-play: on': 'ऑटो-प्ले: चालू', 'Auto-play: off': 'ऑटो-प्ले: बंद',
      'Find a monument on the map': 'नक्शे पर स्मारक खोजें', 'Real photographs, with credit': 'असली तस्वीरें, श्रेय के साथ',
      'Hindi and Gujarati notes, translated and read aloud': 'हिन्दी और ગુજરાતી नोट्स, अनुवाद और पढ़कर सुनाना',
      'Facts come from real documents': 'तथ्य असली दस्तावेज़ों से आते हैं', 'See it in 3D': '3D में देखें', 'Now try it yourself': 'अब खुद आज़माएँ',
      'Rani ki Vav is a stepwell in Patan, Gujarat. Every site sits on the map with its era, type and place. You can search in English, Hindi or Gujarati.':
        'रानी की वाव पाटन, गुजरात की एक बावड़ी है। हर स्थल नक्शे पर अपने काल, प्रकार और स्थान के साथ है। आप अंग्रेज़ी, हिन्दी या गुजराती में खोज सकते हैं।',
      'Free-licensed photos from Wikimedia Commons. Each one names its photographer and licence.':
        'विकिमीडिया कॉमन्स की मुफ़्त-लाइसेंस वाली तस्वीरें। हर तस्वीर के साथ फ़ोटोग्राफ़र और लाइसेंस का नाम है।',
      'A field note written in Hindi. The Translate button gives English and says which translator made it. The Listen button reads text aloud in the browser.':
        'हिन्दी में लिखा एक क्षेत्र-नोट। अनुवाद बटन अंग्रेज़ी देता है और बताता है कि किसने अनुवाद किया। सुनें बटन ब्राउज़र में पाठ पढ़कर सुनाता है।',
      'An approved claim: the fact, the document it came from, and the exact quoted excerpt. A researcher checked it before it went public.':
        'एक स्वीकृत दावा: तथ्य, वह दस्तावेज़ जिससे वह आया, और ठीक उद्धृत अंश। सार्वजनिक होने से पहले एक शोधकर्ता ने इसे जाँचा।',
      'The answer comes only from the archive and cites its sources. If the archive does not know, it says so instead of guessing.':
        'उत्तर केवल संग्रह से आता है और स्रोत बताता है। संग्रह को न पता हो तो वह अंदाज़ा लगाने के बजाय यही कहता है।',
      'A real scan where one exists, otherwise a labelled model. The badge always says which, so nothing generated passes as real.':
        'जहाँ असली स्कैन है वही दिखता है, नहीं तो लेबल लगा मॉडल। बैज हमेशा बताता है कि कौन-सा है, ताकि बनाया हुआ असली न लगे।',
      'Search any monument, open Preserve to read a manuscript with AI, or Identify a monument from a photo.':
        'कोई भी स्मारक खोजें, AI से पांडुलिपि पढ़ने के लिए संरक्षण खोलें, या फ़ोटो से स्मारक पहचानें।'
    },
    gu: {
      'Stepwell': 'વાવ', 'Temple': 'મંદિર', 'Mosque': 'મસ્જિદ', 'Fort': 'કિલ્લો', 'Palace': 'મહેલ', 'Living craft': 'જીવંત હસ્તકલા',
      'Harappan site': 'હડપ્પન સ્થળ', 'Mausoleum': 'મકબરો', 'Memorial': 'સ્મારક', 'Field entry, no site yet': 'ક્ષેત્ર નોંધ, હજી કોઈ સ્થળ નથી',
      'Help build a 3D model': '3D મોડેલ બનાવવામાં મદદ કરો', 'Add your photos': 'તમારા ફોટા ઉમેરો', 'Send photos': 'ફોટા મોકલો',
      'Your name': 'તમારું નામ', 'Then and now': 'ત્યારે અને હવે',
      'Explore heritage (360°)': 'ધરોહર જુઓ (360°)', '360° View': '360° દૃશ્ય', 'Street Walk': 'ગલીમાં ચાલો',
      'Back to monument': 'સ્મારક પર પાછા', 'Fullscreen': 'પૂર્ણ સ્ક્રીન',
      'Aerial 3D': 'ઉપરથી 3D',
      '360° Tours': '360° પ્રવાસ', 'Explore in 360°': '360° માં જુઓ', 'Fly in Google Earth': 'ગૂગલ અર્થમાં ઉડો',
      'Map': 'નકશો', 'Ask': 'પૂછો', 'Identify': 'ઓળખો', 'Connections': 'જોડાણો', 'Preserve': 'સંરક્ષણ',
      'Demo guide': 'ડેમો માર્ગદર્શિકા', 'Take the tour': 'ટૂર શરૂ કરો', 'Menu': 'મેનુ', 'Language': 'ભાષા',
      'Region': 'પ્રદેશ', "Field notes from Gujarat's heritage, placed on the map.": 'ગુજરાતના વારસાની ક્ષેત્ર-નોંધો, નકશા પર.',
      'sites': 'સ્થળો', 'field entries': 'ક્ષેત્ર નોંધો', 'languages': 'ભાષાઓ',
      'Add field entry': 'ક્ષેત્ર નોંધ ઉમેરો', 'Digitise document': 'દસ્તાવેજ ડિજિટાઇઝ કરો',
      'Filters': 'ફિલ્ટર', 'Site type': 'સ્થળનો પ્રકાર', 'Era': 'કાળ', 'Theme': 'વિષય',
      'UNESCO World Heritage only': 'માત્ર યુનેસ્કો વિશ્વ ધરોહર', 'Clear filters': 'ફિલ્ટર સાફ કરો',
      'Build a trail': 'પ્રવાસ-માર્ગ બનાવો', 'Any theme': 'કોઈપણ વિષય', 'Stops': 'પડાવ',
      'Start from my location': 'મારા સ્થાનથી શરૂ કરો', 'Build trail': 'માર્ગ બનાવો', 'Sites on the map': 'નકશા પર સ્થળો',
      'Legend': 'સંકેત', 'Gold ring: UNESCO World Heritage': 'સોનેરી વર્તુળ: યુનેસ્કો વિશ્વ ધરોહર',
      'All centuries': 'બધી સદીઓ', 'Reset': 'રીસેટ', 'Cancel': 'રદ કરો', 'Title': 'શીર્ષક', 'Notes': 'નોંધો',
      'Save entry': 'નોંધ સાચવો', 'Close': 'બંધ કરો', 'Remove': 'દૂર કરો', 'Author': 'લેખક', 'Site': 'સ્થળ',
      'State': 'રાજ્ય', 'Kind': 'પ્રકાર', 'Journal': 'ડાયરી', 'Photo': 'ફોટો', 'Document': 'દસ્તાવેજ',
      'Folklore': 'લોકકથા', 'Location': 'સ્થાન',
      'Add a field entry here': 'અહીં ક્ષેત્ર નોંધ ઉમેરો', 'Translate to English': 'અંગ્રેજીમાં અનુવાદ કરો',
      'Listen': 'સાંભળો', 'Stop reading': 'વાંચન બંધ કરો', 'Reconstruction from photos': 'ફોટા પરથી પુનર્નિર્માણ',
      'View in 3D and walk inside': '3D માં જુઓ અને અંદર ચાલો', 'View an illustrative 3D model': 'ઉદાહરણ 3D મોડેલ જુઓ', 'View the real 3D scan': 'સાચું 3D સ્કેન જુઓ',
      'Field entries': 'ક્ષેત્ર નોંધો', 'Local tradition': 'સ્થાનિક પરંપરા', 'UNESCO World Heritage': 'યુનેસ્કો વિશ્વ ધરોહર',
      'Back to map and search': 'નકશા અને શોધ પર પાછા', 'Back to the map': 'નકશા પર પાછા',
      'Ask the archive': 'સંગ્રહને પૂછો', 'Your question': 'તમારો પ્રશ્ન', 'Try:': 'અજમાવો:', 'Sources': 'સ્ત્રોતો',
      "Answers come only from the archive's reviewed claims, site records and field entries, and every sentence cites its source. If the archive does not say, it tells you so. Ask in English, हिन्दी or ગુજરાતી.":
        'જવાબો ફક્ત સંગ્રહના ચકાસાયેલા દાવા, સ્થળ નોંધો અને ક્ષેત્ર નોંધોમાંથી આવે છે, અને દરેક વાક્ય તેનો સ્ત્રોત જણાવે છે. સંગ્રહમાં જવાબ ન હોય તો તે એ જ કહે છે. અંગ્રેજી, हिन्दी કે ગુજરાતીમાં પૂછો.',
      'Identify a monument from a photo': 'ફોટા પરથી સ્મારક ઓળખો', 'Open this site': 'આ સ્થળ ખોલો', 'Open on the map': 'નકશા પર ખોલો',
      'View in 3D': '3D માં જુઓ',
      'Upload a photograph of a heritage site. AI checks which of the archive\'s sites it shows, and says "not sure" rather than guessing.':
        'કોઈ ધરોહર સ્થળનો ફોટો અપલોડ કરો. AI તપાસે છે કે તે સંગ્રહના કયા સ્થળનો છે, અને અંદાજ લગાવવાને બદલે "ખાતરી નથી" કહે છે.',
      'Knowledge graph': 'જ્ઞાન-આલેખ', 'All India': 'આખું ભારત', 'Nearby sites': 'નજીકના સ્થળો', 'Reviewed claims': 'ચકાસાયેલા દાવા',
      'Themes': 'વિષયો', 'Loading the graph…': 'આલેખ લોડ થઈ રહ્યો છે…', 'Select a node': 'એક નોડ પસંદ કરો', 'Period': 'સમયગાળો', 'Type': 'પ્રકાર',
      'Claim': 'દાવો', 'Site record': 'સ્થળ નોંધ', 'Approved claim': 'મંજૂર દાવો', 'Computed from coordinates': 'કોઓર્ડિનેટ પરથી ગણતરી',
      "How the archive's sites connect through periods, types, states, themes and reviewed claims. Every line says what kind of evidence it rests on.":
        'સંગ્રહના સ્થળો સમયગાળા, પ્રકાર, રાજ્ય, વિષય અને ચકાસાયેલા દાવા દ્વારા કેવી રીતે જોડાયેલા છે. દરેક રેખા જણાવે છે કે તે કયા પ્રકારના પુરાવા પર આધારિત છે.',
      'Approved evidence': 'મંજૂર પુરાવો', 'Find on map': 'નકશા પર શોધો', 'Locate in 3D': '3D માં શોધો',
      'Download permitted original': 'મંજૂર મૂળ નકલ ડાઉનલોડ કરો', 'Loading evidence…': 'પુરાવા લોડ થઈ રહ્યા છે…',
      'Start the 90-second tour (auto-play)': '90 સેકન્ડની ટૂર શરૂ કરો (ઓટો-પ્લે)',
      'Path 1: See it in 3D': 'માર્ગ 1: 3D માં જુઓ', 'Path 2: Read and translate documents': 'માર્ગ 2: દસ્તાવેજ વાંચો અને અનુવાદ કરો',
      'Path 3: Explore the map and connections': 'માર્ગ 3: નકશો અને જોડાણો જુઓ', 'Open Preserve': 'સંરક્ષણ ખોલો',
      'Ask a question': 'પ્રશ્ન પૂછો', 'Open Connections': 'જોડાણો ખોલો', 'Identify a photo': 'ફોટો ઓળખો',
      'Search Rani ki Vav': 'રાણકી વાવ શોધો', 'Walk Old Ahmedabad': 'જૂના અમદાવાદમાં ચાલો',
      'How to read the labels': 'લેબલ કેવી રીતે વાંચવા', 'AI reading': 'AI દ્વારા વાંચેલું', 'Machine translation': 'મશીન અનુવાદ', 'Generated': 'બનાવેલું',
      'Next': 'આગળ', 'Back': 'પાછળ', 'Stop': 'બંધ કરો', 'Finish': 'પૂર્ણ', 'Auto-play: on': 'ઓટો-પ્લે: ચાલુ', 'Auto-play: off': 'ઓટો-પ્લે: બંધ',
      'Find a monument on the map': 'નકશા પર સ્મારક શોધો', 'Real photographs, with credit': 'અસલી તસવીરો, શ્રેય સાથે',
      'Hindi and Gujarati notes, translated and read aloud': 'હિન્દી અને ગુજરાતી નોંધો, અનુવાદ અને મોટેથી વાંચન',
      'Facts come from real documents': 'તથ્યો અસલી દસ્તાવેજોમાંથી આવે છે', 'See it in 3D': '3D માં જુઓ', 'Now try it yourself': 'હવે જાતે અજમાવો',
      'Rani ki Vav is a stepwell in Patan, Gujarat. Every site sits on the map with its era, type and place. You can search in English, Hindi or Gujarati.':
        'રાણકી વાવ ગુજરાતના પાટણમાં આવેલી વાવ છે. દરેક સ્થળ નકશા પર તેના કાળ, પ્રકાર અને સ્થાન સાથે છે. તમે અંગ્રેજી, હિન્દી કે ગુજરાતીમાં શોધી શકો છો.',
      'Free-licensed photos from Wikimedia Commons. Each one names its photographer and licence.':
        'વિકિમીડિયા કોમન્સના મફત-લાઇસન્સવાળા ફોટા. દરેક ફોટા સાથે ફોટોગ્રાફર અને લાઇસન્સનું નામ છે.',
      'A field note written in Hindi. The Translate button gives English and says which translator made it. The Listen button reads text aloud in the browser.':
        'હિન્દીમાં લખેલી એક ક્ષેત્ર-નોંધ. અનુવાદ બટન અંગ્રેજી આપે છે અને કહે છે કે કોણે અનુવાદ કર્યો. સાંભળો બટન બ્રાઉઝરમાં લખાણ મોટેથી વાંચે છે.',
      'An approved claim: the fact, the document it came from, and the exact quoted excerpt. A researcher checked it before it went public.':
        'એક મંજૂર દાવો: તથ્ય, તે જે દસ્તાવેજમાંથી આવ્યું અને ચોક્કસ ટાંકેલો અંશ. જાહેર થતાં પહેલાં સંશોધકે તેને ચકાસ્યો.',
      'The answer comes only from the archive and cites its sources. If the archive does not know, it says so instead of guessing.':
        'જવાબ ફક્ત સંગ્રહમાંથી આવે છે અને સ્ત્રોત જણાવે છે. સંગ્રહને ખબર ન હોય તો તે અંદાજ લગાવવાને બદલે એ જ કહે છે.',
      'A real scan where one exists, otherwise a labelled model. The badge always says which, so nothing generated passes as real.':
        'જ્યાં અસલી સ્કેન હોય ત્યાં તે, નહીં તો લેબલવાળું મોડેલ. બેજ હંમેશા જણાવે છે કે કયું છે, જેથી બનાવેલું અસલી ન લાગે.',
      'Search any monument, open Preserve to read a manuscript with AI, or Identify a monument from a photo.':
        'કોઈપણ સ્મારક શોધો, AI થી હસ્તપ્રત વાંચવા સંરક્ષણ ખોલો, અથવા ફોટા પરથી સ્મારક ઓળખો.'
    }
  };
  /* ---- more strings, state names and rules (also listed in i18n_review.md for a native-speaker check) ---- */
  var STATES = {
    'hi': { 'Gujarat': 'गुजरात', 'Uttar Pradesh': 'उत्तर प्रदेश', 'Rajasthan': 'राजस्थान', 'Telangana': 'तेलंगाना', 'Delhi': 'दिल्ली',
      'Maharashtra': 'महाराष्ट्र', 'Tamil Nadu': 'तमिलनाडु', 'Kerala': 'केरल', 'West Bengal': 'पश्चिम बंगाल', 'Haryana': 'हरियाणा',
      'Karnataka': 'कर्नाटक', 'Madhya Pradesh': 'मध्य प्रदेश', 'Punjab': 'पंजाब', 'Bihar': 'बिहार', 'Odisha': 'ओडिशा',
      'Andhra Pradesh': 'आंध्र प्रदेश', 'Assam': 'असम', 'Goa': 'गोवा', 'Himachal Pradesh': 'हिमाचल प्रदेश', 'Meghalaya': 'मेघालय' },
    'gu': { 'Gujarat': 'ગુજરાત', 'Uttar Pradesh': 'ઉત્તર પ્રદેશ', 'Rajasthan': 'રાજસ્થાન', 'Telangana': 'તેલંગાણા', 'Delhi': 'દિલ્હી',
      'Maharashtra': 'મહારાષ્ટ્ર', 'Tamil Nadu': 'તમિલનાડુ', 'Kerala': 'કેરળ', 'West Bengal': 'પશ્ચિમ બંગાળ', 'Haryana': 'હરિયાણા',
      'Karnataka': 'કર્ણાટક', 'Madhya Pradesh': 'મધ્ય પ્રદેશ', 'Punjab': 'પંજાબ', 'Bihar': 'બિહાર', 'Odisha': 'ઓડિશા',
      'Andhra Pradesh': 'આંધ્ર પ્રદેશ', 'Assam': 'આસામ', 'Goa': 'ગોવા', 'Himachal Pradesh': 'હિમાચલ પ્રદેશ', 'Meghalaya': 'મેઘાલય' }
  };
  var MORE = {
    'hi': {
      'Search in English, हिन्दी or ગુજરાતી': 'अंग्रेज़ी, हिन्दी या ગુજરાતી में खोजें',
      'Fly in Google Earth': 'गूगल अर्थ में उड़ें', 'Real 3D you can fly around, where Google has it.': 'असली 3D, जहाँ गूगल के पास है, उसके चारों ओर उड़ें।',
      'Best match': 'सबसे सटीक', 'Loading monuments…': 'स्मारक लोड हो रहे हैं…',
      'Walking not available here, look around in 360° View': 'यहाँ चलना उपलब्ध नहीं है, 360° दृश्य में चारों ओर देखें',
      'Walking is not available here. Look around in 360° View.': 'यहाँ चलना उपलब्ध नहीं है। 360° दृश्य में चारों ओर देखें।',
      'Try as demo researcher': 'डेमो शोधकर्ता के रूप में आज़माएँ', 'Judging or exploring? No account needed.': 'परख रहे हैं या देख रहे हैं? खाते की ज़रूरत नहीं।',
      'Satellite': 'उपग्रह', 'Top view': 'ऊपर से', 'Tilt': 'झुकाव', 'Rotate left': 'बाएँ घुमाएँ', 'Rotate right': 'दाएँ घुमाएँ', 'Closer': 'पास', 'Farther': 'दूर',
      'Auto-orbit': 'अपने-आप घूमें', 'Satellite unavailable, showing the plain map.': 'उपग्रह चित्र उपलब्ध नहीं, सादा नक्शा दिखाया जा रहा है।',
      'Choose a monument on the map first.': 'पहले नक्शे पर कोई स्मारक चुनें।', 'Sites on the map': 'नक्शे पर स्थल', 'Filters': 'फ़िल्टर',
      'Clear filters': 'फ़िल्टर हटाएँ', 'Site type': 'स्थल का प्रकार', 'Era': 'काल', 'Theme': 'विषय', 'Region': 'क्षेत्र',
      'UNESCO World Heritage only': 'केवल यूनेस्को विश्व धरोहर', 'Build a trail': 'यात्रा-मार्ग बनाएँ', 'Search the archive': 'अभिलेख खोजें',
      'Legend': 'संकेत', 'sites': 'स्थल', 'field entries': 'क्षेत्र प्रविष्टियाँ', 'Add field entry': 'क्षेत्र प्रविष्टि जोड़ें'
    },
    'gu': {
      'Search in English, हिन्दी or ગુજરાતી': 'અંગ્રેજી, हिन्दी અથવા ગુજરાતીમાં શોધો',
      'Fly in Google Earth': 'ગૂગલ અર્થમાં ઉડો', 'Real 3D you can fly around, where Google has it.': 'સાચું 3D, જ્યાં ગૂગલ પાસે છે ત્યાં તેની આસપાસ ઉડો.',
      'Best match': 'શ્રેષ્ઠ મેળ', 'Loading monuments…': 'સ્મારકો લોડ થઈ રહ્યાં છે…',
      'Walking not available here, look around in 360° View': 'અહીં ચાલવું ઉપલબ્ધ નથી, 360° દૃશ્યમાં આસપાસ જુઓ',
      'Walking is not available here. Look around in 360° View.': 'અહીં ચાલવું ઉપલબ્ધ નથી. 360° દૃશ્યમાં આસપાસ જુઓ.',
      'Try as demo researcher': 'ડેમો સંશોધક તરીકે અજમાવો', 'Judging or exploring? No account needed.': 'ચકાસી રહ્યા છો કે જોઈ રહ્યા છો? ખાતાની જરૂર નથી.',
      'Satellite': 'ઉપગ્રહ', 'Top view': 'ઉપરથી', 'Tilt': 'ઝુકાવ', 'Rotate left': 'ડાબે ફેરવો', 'Rotate right': 'જમણે ફેરવો', 'Closer': 'નજીક', 'Farther': 'દૂર',
      'Auto-orbit': 'આપમેળે ફરો', 'Satellite unavailable, showing the plain map.': 'ઉપગ્રહ ચિત્ર ઉપલબ્ધ નથી, સાદો નકશો બતાવ્યો છે.',
      'Choose a monument on the map first.': 'પહેલા નકશા પર સ્મારક પસંદ કરો.', 'Sites on the map': 'નકશા પરના સ્થળો', 'Filters': 'ફિલ્ટર',
      'Clear filters': 'ફિલ્ટર હટાવો', 'Site type': 'સ્થળનો પ્રકાર', 'Era': 'કાળ', 'Theme': 'વિષય', 'Region': 'પ્રદેશ',
      'UNESCO World Heritage only': 'ફક્ત યુનેસ્કો વિશ્વ ધરોહર', 'Build a trail': 'માર્ગ બનાવો', 'Search the archive': 'આર્કાઇવ શોધો',
      'Legend': 'સંકેત', 'sites': 'સ્થળો', 'field entries': 'ક્ષેત્ર નોંધો', 'Add field entry': 'ક્ષેત્ર નોંધ ઉમેરો'
    }
  };
  Object.assign(MORE.hi, {
      'The archive has no record that answers this.': 'अभिलेख में इसका उत्तर देने वाला कोई रिकॉर्ड नहीं है।',
      'Virasat Atlas only answers from its own reviewed records, so it says so instead of guessing.': 'विरासत एटलस केवल अपने जाँचे गए रिकॉर्ड से उत्तर देता है, इसलिए अनुमान लगाने के बजाय यह बता देता है।',
      'Closest places the archive does know:': 'अभिलेख में मौजूद सबसे नज़दीकी स्थान:',
      'Show all facts': 'सभी तथ्य दिखाएँ',
      'See the page it comes from': 'वह पृष्ठ देखें जहाँ से यह आया है',
      'Stated in the source': 'स्रोत में लिखा है',
      'Interpretation': 'व्याख्या',
      'Needs checking': 'जाँच बाकी',
      'Monument passport (one page, PDF)': 'स्मारक पासपोर्ट (एक पृष्ठ, PDF)',
      'Photo, sourced facts, dates and QR codes on one printable page.': 'फ़ोटो, स्रोत सहित तथ्य, तिथियाँ और QR कोड एक छपने योग्य पृष्ठ पर।',
      'Show in Gujarati script': 'गुजराती लिपि में दिखाएँ',
      'Show in Devanagari script': 'देवनागरी लिपि में दिखाएँ',
      'Save as PDF': 'PDF के रूप में सहेजें',
      'Reading accuracy': 'पढ़ने की सटीकता',
      'How accurately does the archive read?': 'अभिलेख कितनी सटीकता से पढ़ता है?',
      'Where this comes from': 'यह कहाँ से आया है',
      'The highlighted line is where the quoted words appear on the original page.': 'चिह्नित पंक्ति वही है जहाँ ये शब्द मूल पृष्ठ पर लिखे हैं।',
      'The original of this source is private, so only the approved wording is shown.': 'इस स्रोत का मूल निजी है, इसलिए केवल स्वीकृत शब्द दिखाए गए हैं।',
      'Dates in the archive': 'अभिलेख में तिथियाँ',
      'From the description': 'विवरण से',
      'Show all dates': 'सभी तिथियाँ दिखाएँ',
      'Show fewer': 'कम दिखाएँ',
      'Loading satellite…': 'उपग्रह चित्र लोड हो रहे हैं…',
      'Translated:': 'अनुवाद:',
      'Copy link': 'लिंक कॉपी करें',
      'Experimental': 'प्रायोगिक',
      'Open the map': 'नक्शा खोलें',
      'Any monument on the map': 'नक्शे पर कोई भी स्मारक',
      'More ways to see a monument in 3D': 'स्मारक को 3D में देखने के और तरीके',
      'Rebuilt from real photos': 'असली फ़ोटो से दोबारा बनाया गया',
      'Start the walk': 'सैर शुरू करें',
      '3D': '3D',
      'Start here': 'यहाँ से शुरू करें',
      'Share': 'साझा करें',
      'Link copied': 'लिंक कॉपी हो गया',
      'Copy a link that opens this monument.': 'इस स्मारक को खोलने वाला लिंक कॉपी करें।',
      'Show in Connections': 'संबंधों में दिखाएँ',
      'See how this place links to periods, types and claims.': 'देखें कि यह स्थान कालों, प्रकारों और दावों से कैसे जुड़ता है।',
      'Expand all': 'सब फैलाएँ',
      'Explore the map': 'नक्शा देखें',
      'Take the 90-second tour': '90 सेकंड का दौरा करें',
      'Explore Gujarat\'s heritage on a map, in 360° and 3D, with every fact sourced.': 'गुजरात की धरोहर को नक्शे पर, 360° और 3D में देखें, हर तथ्य के स्रोत के साथ।',
      '360° view, 3D, reviewed facts and answers': '360° दृश्य, 3D, जाँचे गए तथ्य और उत्तर',
      'Choose photo': 'फ़ोटो चुनें',
      'Drop a photo here': 'फ़ोटो यहाँ छोड़ें',
      'No photo handy? Try one of these:': 'फ़ोटो नहीं है? इनमें से कोई आज़माएँ:',
      'Walkable': 'चलने योग्य',
      'Open the reconstruction': 'पुनर्निर्माण खोलें',
      'Upload': 'अपलोड',
      'Read': 'पढ़ें',
      'Translate': 'अनुवाद',
      'Review': 'समीक्षा',
      'Reviewed claim': 'जाँचा गया दावा',
      'Field entry': 'क्षेत्र प्रविष्टि',
      'Field notes from Gujarat\'s heritage, placed on the map.': 'गुजरात की धरोहर के क्षेत्र-नोट, नक्शे पर।',
      'Click the map to place the entry.': 'प्रविष्टि रखने के लिए नक्शे पर क्लिक करें।',
      'Tags found in your text': 'आपके पाठ में मिले टैग',
      'Match to the nearest site automatically': 'सबसे नज़दीकी स्थल से अपने-आप जोड़ें',
      'Drop a pin on the map': 'नक्शे पर पिन लगाएँ',
      'No location set': 'कोई स्थान तय नहीं',
      'Scan or photo': 'स्कैन या फ़ोटो',
      'Language of the page': 'पृष्ठ की भाषा',
      'Hindi and English': 'हिन्दी और अंग्रेज़ी',
      'Gujarati and English': 'गुजराती और अंग्रेज़ी',
      'English': 'अंग्रेज़ी',
      'Read text': 'पाठ पढ़ें',
      'Recognised text': 'पहचाना गया पाठ',
      'Save as entry': 'प्रविष्टि के रूप में सहेजें',
      'Leave unattached': 'किसी स्थल से न जोड़ें',
      'Atlas controls': 'एटलस के नियंत्रण',
      'Expand or collapse the panel': 'पैनल खोलें या समेटें',
      'Archive size': 'अभिलेख का आकार',
      'Map of Gujarat heritage sites': 'गुजरात के धरोहर स्थलों का नक्शा',
      'Filter sites by century': 'सदी के अनुसार स्थल छाँटें',
      'Earliest century': 'सबसे पहली सदी',
      'Latest century': 'सबसे बाद की सदी',
      'Site details': 'स्थल का विवरण',
      'What did you see, hear or read here? Any language works.': 'यहाँ आपने क्या देखा, सुना या पढ़ा? किसी भी भाषा में लिखें।',
      'Type a state, e.g. Rajasthan (optional)': 'राज्य लिखें, जैसे राजस्थान (वैकल्पिक)',
      'Look around real heritage sites in street-level 360° imagery, from inside the monument wherever it exists. Pick a monument, then turn, zoom and follow the arrows where the imagery is connected.': 'असली धरोहर स्थलों को सड़क-स्तर की 360° तस्वीरों में देखें, जहाँ उपलब्ध हो वहाँ स्मारक के भीतर से। कोई स्मारक चुनें, फिर घुमाएँ, ज़ूम करें और जहाँ तस्वीरें जुड़ी हैं वहाँ तीरों का पालन करें।',
      'Search monuments': 'स्मारक खोजें',
      'Search a monument': 'स्मारक खोजें',
      'All states': 'सभी राज्य',
      'Imagery is from Google Street View and from Mapillary contributors (CC BY-SA 4.0), shown through their own official embedded viewers with credit. Where a monument has no 360° imagery of its own, the map is shown instead.': 'तस्वीरें गूगल स्ट्रीट व्यू और मैपिलरी योगदानकर्ताओं (CC BY-SA 4.0) से हैं, उनके अपने आधिकारिक व्यूअर में श्रेय सहित दिखाई गई हैं। जहाँ किसी स्मारक की अपनी 360° तस्वीरें नहीं हैं, वहाँ नक्शा दिखाया जाता है।',
      'Explore heritage': 'धरोहर देखें',
      'Loading…': 'लोड हो रहा है…',
      'Ways to explore': 'देखने के तरीके',
      'Viewpoints': 'दृश्य-बिंदु',
      'Answers come only from the archive\'s reviewed claims, site records and field entries, and every sentence cites its source. If the archive does not say, it tells you so. Ask in English, हिन्दी or ગુજરાતી.': 'उत्तर केवल अभिलेख के जाँचे गए दावों, स्थल-अभिलेखों और क्षेत्र-प्रविष्टियों से आते हैं, और हर वाक्य अपना स्रोत बताता है। अभिलेख में न हो तो वह यह बता देता है। अंग्रेज़ी, हिन्दी या ગુજરાતી में पूछें।',
      'How many storeys does Rani ki Vav have?': 'रानी की वाव में कितनी मंज़िलें हैं?',
      'Where is the Sun Temple?': 'सूर्य मंदिर कहाँ है?',
      'Answers are written by AI from the passages above only. Check the sources before relying on them.': 'उत्तर AI ने केवल ऊपर के अंशों से लिखे हैं। भरोसा करने से पहले स्रोत जाँच लें।',
      'Photograph (JPEG, PNG, WebP or GIF, up to 6 MB)': 'फ़ोटो (JPEG, PNG, WebP या GIF, 6 MB तक)',
      'I agree to send this photo to Google\'s AI service to be identified. Virasat Atlas does not store it.': 'मैं इस फ़ोटो को पहचान के लिए गूगल की AI सेवा को भेजने के लिए सहमत हूँ। विरासत एटलस इसे सहेजता नहीं है।',
      'An AI identification can be wrong. Check it against the site\'s record before relying on it.': 'AI की पहचान ग़लत हो सकती है। भरोसा करने से पहले स्थल के अभिलेख से मिलान करें।',
      'How the archive\'s sites connect through periods, types, states, themes and reviewed claims. Every line says what kind of evidence it rests on.': 'अभिलेख के स्थल कालों, प्रकारों, राज्यों, विषयों और जाँचे गए दावों से कैसे जुड़ते हैं। हर रेखा बताती है कि वह किस तरह के प्रमाण पर टिकी है।',
      'Click a site, period, type, state, theme or claim to see how it connects.': 'कोई स्थल, काल, प्रकार, राज्य, विषय या दावा चुनें और देखें कि वह कैसे जुड़ता है।',
      'Knowledge graph of heritage sites': 'धरोहर स्थलों का ज्ञान-ग्राफ़',
      'The tours could not be loaded. Check your connection and try again.': 'दौरे लोड नहीं हो सके। अपना कनेक्शन जाँचें और फिर कोशिश करें।',
      'No monument matches. Clear the search or choose another state.': 'कोई स्मारक मेल नहीं खाता। खोज हटाएँ या दूसरा राज्य चुनें।'
  });
  Object.assign(MORE.gu, {
      'The archive has no record that answers this.': 'આર્કાઇવમાં આનો જવાબ આપતો કોઈ રેકોર્ડ નથી.',
      'Virasat Atlas only answers from its own reviewed records, so it says so instead of guessing.': 'વિરાસત એટલાસ ફક્ત પોતાના ચકાસાયેલા રેકોર્ડમાંથી જવાબ આપે છે, તેથી અનુમાન કરવાને બદલે તે જણાવી દે છે.',
      'Closest places the archive does know:': 'આર્કાઇવમાં હોય તેવાં સૌથી નજીકનાં સ્થળો:',
      'Show all facts': 'બધી હકીકતો બતાવો',
      'See the page it comes from': 'તે પાનું જુઓ જ્યાંથી આ આવ્યું છે',
      'Stated in the source': 'સ્રોતમાં લખેલું છે',
      'Interpretation': 'અર્થઘટન',
      'Needs checking': 'ચકાસણી બાકી',
      'Monument passport (one page, PDF)': 'સ્મારક પાસપોર્ટ (એક પાનું, PDF)',
      'Photo, sourced facts, dates and QR codes on one printable page.': 'ફોટો, સ્રોત સાથેની હકીકતો, તારીખો અને QR કોડ એક છાપી શકાય તેવા પાના પર.',
      'Show in Gujarati script': 'ગુજરાતી લિપિમાં બતાવો',
      'Show in Devanagari script': 'દેવનાગરી લિપિમાં બતાવો',
      'Save as PDF': 'PDF તરીકે સાચવો',
      'Reading accuracy': 'વાંચવાની ચોકસાઈ',
      'How accurately does the archive read?': 'આર્કાઇવ કેટલી ચોકસાઈથી વાંચે છે?',
      'Where this comes from': 'આ ક્યાંથી આવ્યું છે',
      'The highlighted line is where the quoted words appear on the original page.': 'ચિહ્નિત પંક્તિ એ જ છે જ્યાં આ શબ્દો મૂળ પાના પર લખેલા છે.',
      'The original of this source is private, so only the approved wording is shown.': 'આ સ્રોતનું મૂળ ખાનગી છે, તેથી ફક્ત મંજૂર શબ્દો બતાવ્યા છે.',
      'Dates in the archive': 'આર્કાઇવમાં તારીખો',
      'From the description': 'વર્ણનમાંથી',
      'Show all dates': 'બધી તારીખો બતાવો',
      'Show fewer': 'ઓછું બતાવો',
      'Loading satellite…': 'ઉપગ્રહ ચિત્ર લોડ થઈ રહ્યાં છે…',
      'Translated:': 'અનુવાદ:',
      'Copy link': 'લિંક કૉપી કરો',
      'Experimental': 'પ્રાયોગિક',
      'Open the map': 'નકશો ખોલો',
      'Any monument on the map': 'નકશા પરનું કોઈ પણ સ્મારક',
      'More ways to see a monument in 3D': 'સ્મારકને 3D માં જોવાની વધુ રીતો',
      'Rebuilt from real photos': 'સાચા ફોટા પરથી ફરી બનાવેલું',
      'Start the walk': 'ચાલવાનું શરૂ કરો',
      '3D': '3D',
      'Start here': 'અહીંથી શરૂ કરો',
      'Share': 'શેર કરો',
      'Link copied': 'લિંક કૉપી થઈ',
      'Copy a link that opens this monument.': 'આ સ્મારક ખોલતી લિંક કૉપી કરો.',
      'Show in Connections': 'જોડાણોમાં બતાવો',
      'See how this place links to periods, types and claims.': 'જુઓ કે આ સ્થળ કાળ, પ્રકાર અને દાવા સાથે કેવી રીતે જોડાય છે.',
      'Expand all': 'બધું ફેલાવો',
      'Explore the map': 'નકશો જુઓ',
      'Take the 90-second tour': '90 સેકન્ડનો પ્રવાસ કરો',
      'Explore Gujarat\'s heritage on a map, in 360° and 3D, with every fact sourced.': 'ગુજરાતનો વારસો નકશા પર, 360° અને 3D માં જુઓ, દરેક હકીકતના સ્રોત સાથે.',
      '360° view, 3D, reviewed facts and answers': '360° દૃશ્ય, 3D, ચકાસાયેલી હકીકતો અને જવાબો',
      'Choose photo': 'ફોટો પસંદ કરો',
      'Drop a photo here': 'ફોટો અહીં મૂકો',
      'No photo handy? Try one of these:': 'ફોટો નથી? આમાંથી કોઈ અજમાવો:',
      'Walkable': 'ચાલી શકાય તેવું',
      'Open the reconstruction': 'પુનર્નિર્માણ ખોલો',
      'Upload': 'અપલોડ',
      'Read': 'વાંચો',
      'Translate': 'અનુવાદ',
      'Review': 'સમીક્ષા',
      'Reviewed claim': 'ચકાસાયેલ દાવો',
      'Field entry': 'ક્ષેત્ર નોંધ',
      'Field notes from Gujarat\'s heritage, placed on the map.': 'ગુજરાતના વારસાની ક્ષેત્ર-નોંધો, નકશા પર.',
      'Click the map to place the entry.': 'નોંધ મૂકવા નકશા પર ક્લિક કરો.',
      'Tags found in your text': 'તમારા લખાણમાં મળેલા ટૅગ',
      'Match to the nearest site automatically': 'સૌથી નજીકના સ્થળ સાથે આપમેળે જોડો',
      'Drop a pin on the map': 'નકશા પર પિન મૂકો',
      'No location set': 'કોઈ સ્થાન નક્કી નથી',
      'Scan or photo': 'સ્કૅન અથવા ફોટો',
      'Language of the page': 'પાનાની ભાષા',
      'Hindi and English': 'હિન્દી અને અંગ્રેજી',
      'Gujarati and English': 'ગુજરાતી અને અંગ્રેજી',
      'English': 'અંગ્રેજી',
      'Read text': 'લખાણ વાંચો',
      'Recognised text': 'ઓળખાયેલું લખાણ',
      'Save as entry': 'નોંધ તરીકે સાચવો',
      'Leave unattached': 'કોઈ સ્થળ સાથે ન જોડો',
      'Atlas controls': 'એટલાસના નિયંત્રણો',
      'Expand or collapse the panel': 'પૅનલ ખોલો અથવા સંકેલો',
      'Archive size': 'આર્કાઇવનું કદ',
      'Map of Gujarat heritage sites': 'ગુજરાતના વારસા સ્થળોનો નકશો',
      'Filter sites by century': 'સદી પ્રમાણે સ્થળો ગાળો',
      'Earliest century': 'સૌથી પહેલી સદી',
      'Latest century': 'સૌથી પછીની સદી',
      'Site details': 'સ્થળની વિગત',
      'What did you see, hear or read here? Any language works.': 'અહીં તમે શું જોયું, સાંભળ્યું કે વાંચ્યું? કોઈ પણ ભાષામાં લખો.',
      'Type a state, e.g. Rajasthan (optional)': 'રાજ્ય લખો, જેમ કે રાજસ્થાન (વૈકલ્પિક)',
      'Look around real heritage sites in street-level 360° imagery, from inside the monument wherever it exists. Pick a monument, then turn, zoom and follow the arrows where the imagery is connected.': 'સાચા વારસા સ્થળોને શેરી-સ્તરની 360° તસવીરોમાં જુઓ, જ્યાં ઉપલબ્ધ હોય ત્યાં સ્મારકની અંદરથી. સ્મારક પસંદ કરો, પછી ફેરવો, ઝૂમ કરો અને જ્યાં તસવીરો જોડાયેલી છે ત્યાં તીરને અનુસરો.',
      'Search monuments': 'સ્મારકો શોધો',
      'Search a monument': 'સ્મારક શોધો',
      'All states': 'બધાં રાજ્યો',
      'Imagery is from Google Street View and from Mapillary contributors (CC BY-SA 4.0), shown through their own official embedded viewers with credit. Where a monument has no 360° imagery of its own, the map is shown instead.': 'તસવીરો ગૂગલ સ્ટ્રીટ વ્યૂ અને મેપિલરી ફાળો આપનારાઓ (CC BY-SA 4.0) તરફથી છે, તેમના પોતાના સત્તાવાર વ્યૂઅરમાં શ્રેય સાથે બતાવાઈ છે. જ્યાં સ્મારકની પોતાની 360° તસવીરો નથી, ત્યાં નકશો બતાવાય છે.',
      'Explore heritage': 'ધરોહર જુઓ',
      'Loading…': 'લોડ થઈ રહ્યું છે…',
      'Ways to explore': 'જોવાની રીતો',
      'Viewpoints': 'દૃષ્ટિબિંદુઓ',
      'Answers come only from the archive\'s reviewed claims, site records and field entries, and every sentence cites its source. If the archive does not say, it tells you so. Ask in English, हिन्दी or ગુજરાતી.': 'જવાબો ફક્ત આર્કાઇવના ચકાસાયેલા દાવા, સ્થળ-નોંધો અને ક્ષેત્ર-નોંધોમાંથી આવે છે, અને દરેક વાક્ય તેનો સ્રોત જણાવે છે. આર્કાઇવમાં ન હોય તો તે જણાવી દે છે. અંગ્રેજી, हिन्दी અથવા ગુજરાતીમાં પૂછો.',
      'How many storeys does Rani ki Vav have?': 'રાણકી વાવમાં કેટલા માળ છે?',
      'Where is the Sun Temple?': 'સૂર્ય મંદિર ક્યાં આવેલું છે?',
      'Answers are written by AI from the passages above only. Check the sources before relying on them.': 'જવાબો AI એ ફક્ત ઉપરના અંશોમાંથી લખ્યા છે. ભરોસો કરતા પહેલાં સ્રોત તપાસો.',
      'Photograph (JPEG, PNG, WebP or GIF, up to 6 MB)': 'ફોટો (JPEG, PNG, WebP અથવા GIF, 6 MB સુધી)',
      'I agree to send this photo to Google\'s AI service to be identified. Virasat Atlas does not store it.': 'હું આ ફોટો ઓળખ માટે ગૂગલની AI સેવાને મોકલવા સંમત છું. વિરાસત એટલાસ તેને સાચવતું નથી.',
      'An AI identification can be wrong. Check it against the site\'s record before relying on it.': 'AI ની ઓળખ ખોટી હોઈ શકે. ભરોસો કરતા પહેલાં સ્થળની નોંધ સાથે સરખાવો.',
      'How the archive\'s sites connect through periods, types, states, themes and reviewed claims. Every line says what kind of evidence it rests on.': 'આર્કાઇવના સ્થળો કાળ, પ્રકાર, રાજ્ય, વિષય અને ચકાસાયેલા દાવા દ્વારા કેવી રીતે જોડાય છે. દરેક રેખા જણાવે છે કે તે કેવા પુરાવા પર ટકેલી છે.',
      'Click a site, period, type, state, theme or claim to see how it connects.': 'સ્થળ, કાળ, પ્રકાર, રાજ્ય, વિષય કે દાવો પસંદ કરો અને જુઓ કે તે કેવી રીતે જોડાય છે.',
      'Knowledge graph of heritage sites': 'વારસા સ્થળોનો જ્ઞાન-આલેખ',
      'The tours could not be loaded. Check your connection and try again.': 'પ્રવાસો લોડ થઈ શક્યા નથી. તમારું કનેક્શન તપાસો અને ફરી પ્રયાસ કરો.',
      'No monument matches. Clear the search or choose another state.': 'કોઈ સ્મારક મેળ ખાતું નથી. શોધ હટાવો અથવા બીજું રાજ્ય પસંદ કરો.'
  });
  ['hi', 'gu'].forEach(function (l) {
    Object.keys(MORE[l]).forEach(function (k) { if (!T[l][k]) T[l][k] = MORE[l][k]; });   // never overwrite an earlier, reviewed string
    Object.keys(STATES[l]).forEach(function (k) { if (!T[l][k]) T[l][k] = STATES[l][k]; });
  });
  // Numbers through one helper so grouping follows the language (digits stay Latin, as in most Indian interfaces).
  function fmt(l, n) { try { return new Intl.NumberFormat(l === 'hi' ? 'hi-IN' : 'gu-IN').format(Number(n)); } catch (e) { return String(n); } }
  var ORD = {
    hi: function (n) { n = +n; return ({ 1: 'पहली', 2: 'दूसरी', 3: 'तीसरी', 4: 'चौथी' })[n] || n + 'वीं'; },
    gu: function (n) { n = +n; return ({ 1: 'પહેલી', 2: 'બીજી', 3: 'ત્રીજી', 4: 'ચોથી', 5: 'પાંચમી', 6: 'છઠ્ઠી' })[n] || n + 'મી'; }
  };
  function century(l, n, bce) { return (bce ? (l === 'hi' ? 'ईसा पूर्व ' : 'ઈ.સ. પૂર્વે ') : '') + ORD[l](n) + (l === 'hi' ? ' सदी' : ' સદી'); }
  var CENT = '(\\d+)(?:st|nd|rd|th) c\\.( BCE)?';
  function rulesFor(l) {
    return [
      [/^Step (\d+) of (\d+)$/, l === 'hi' ? 'चरण $1 / $2' : 'પગલું $1 / $2'],
      [new RegExp('^' + CENT + '$'), function (m, n, b) { return century(l, n, b); }],
      [new RegExp('^' + CENT + ' to ' + CENT + '$'), function (m, a, ab, c, cb) { return century(l, a, ab) + ' – ' + century(l, c, cb); }],
      [/^Sourced facts \((\d+)\)$/, function (m, n) { return (l === 'hi' ? 'स्रोत सहित तथ्य' : 'સ્રોત સાથેની હકીકતો') + ' (' + fmt(l, n) + ')'; }],
      [/^(\d+) of (\d+) monuments? with a 360° view$/, function (m, a, b) { return l === 'hi' ? fmt(l, b) + ' में से ' + fmt(l, a) + ' स्मारकों में 360° दृश्य' : fmt(l, b) + ' માંથી ' + fmt(l, a) + ' સ્મારકોમાં 360° દૃશ્ય'; }],
      [/^(\d+) of (\d+) sites? shown$/, function (m, a, b) { return l === 'hi' ? fmt(l, b) + ' में से ' + fmt(l, a) + ' स्थल दिखाए गए' : fmt(l, b) + ' માંથી ' + fmt(l, a) + ' સ્થળો બતાવ્યાં'; }],
      [/^(.+?) \((\d+)\)$/, function (m, name, n) {
        var shown = name === 'All India' ? T[l]['All India'] : (T[l][name] || null);
        return shown ? shown + ' (' + fmt(l, n) + ')' : m;
      }]
    ];
  }
  var RULES = { hi: rulesFor('hi'), gu: rulesFor('gu') };

  /* Counts with the right singular or plural: VirasatI18n.count(1, 'state') is "1 state", count(2, 'state') is "2 states",
     and in Hindi and Gujarati the matching words. Plural category comes from Intl.PluralRules. */
  var NOUNS = {
    site: { en: ['site', 'sites'], hi: ['स्थल', 'स्थल'], gu: ['સ્થળ', 'સ્થળો'] },
    period: { en: ['period', 'periods'], hi: ['काल', 'काल'], gu: ['કાળ', 'કાળ'] },
    type: { en: ['type', 'types'], hi: ['प्रकार', 'प्रकार'], gu: ['પ્રકાર', 'પ્રકાર'] },
    state: { en: ['state', 'states'], hi: ['राज्य', 'राज्य'], gu: ['રાજ્ય', 'રાજ્યો'] },
    theme: { en: ['theme', 'themes'], hi: ['विषय', 'विषय'], gu: ['વિષય', 'વિષયો'] },
    claim: { en: ['reviewed claim', 'reviewed claims'], hi: ['जाँचा गया दावा', 'जाँचे गए दावे'], gu: ['ચકાસાયેલ દાવો', 'ચકાસાયેલા દાવા'] },
    connection: { en: ['connection', 'connections'], hi: ['संबंध', 'संबंध'], gu: ['જોડાણ', 'જોડાણો'] },
    monument: { en: ['monument', 'monuments'], hi: ['स्मारक', 'स्मारक'], gu: ['સ્મારક', 'સ્મારકો'] },
    viewpoint: { en: ['viewpoint', 'viewpoints'], hi: ['दृश्य-बिंदु', 'दृश्य-बिंदु'], gu: ['દૃષ્ટિબિંદુ', 'દૃષ્ટિબિંદુઓ'] },
    photo: { en: ['photo', 'photos'], hi: ['फ़ोटो', 'फ़ोटो'], gu: ['ફોટો', 'ફોટા'] },
    entry: { en: ['field entry', 'field entries'], hi: ['क्षेत्र प्रविष्टि', 'क्षेत्र प्रविष्टियाँ'], gu: ['ક્ષેત્ર નોંધ', 'ક્ષેત્ર નોંધો'] }
  };
  function count(n, key, forceLang) {
    var l = forceLang || lang, forms = (NOUNS[key] || {})[l] || (NOUNS[key] || {}).en;
    if (!forms) return String(n);
    var rules = new Intl.PluralRules(l === 'hi' ? 'hi' : l === 'gu' ? 'gu' : 'en');
    var word = forms[rules.select(Number(n)) === 'one' ? 0 : 1];
    return (l === 'en' ? String(n) : fmt(l, n)) + ' ' + word;
  }
  var ATTRS = ['placeholder', 'aria-label', 'title'];
  var lang = 'en', origText = new WeakMap(), origAttr = new WeakMap(), pending = false;

  function norm(s) { return s.replace(/\s+/g, ' ').trim(); }
  function lookup(l, s) {
    var key = norm(s);
    if (!key || l === 'en') return null;
    if (T[l][key]) return T[l][key];
    var rules = RULES[l] || [];
    for (var i = 0; i < rules.length; i++) {
      if (rules[i][0].test(key)) { var out = key.replace(rules[i][0], rules[i][1]); if (out !== key) return out; }
    }
    return null;
  }
  function skip(node) {
    for (var p = node.nodeType === 3 ? node.parentNode : node; p && p.nodeType === 1; p = p.parentNode) {
      var t = p.tagName;
      if (t === 'SCRIPT' || t === 'STYLE' || t === 'TEXTAREA' || p.hasAttribute('data-no-i18n')) return true;
    }
    return false;
  }
  // Each translated node remembers {orig, shown}. If the page changes the text itself, the new text is treated as fresh English.
  function doText(node) {
    var rec = origText.get(node), cur = node.nodeValue;
    if (rec && cur === rec.shown) cur = rec.orig; else rec = null;
    var hit = lookup(lang, cur);
    if (hit) {
      var lead = (cur.match(/^\s*/) || [''])[0], trail = (cur.match(/\s*$/) || [''])[0], out = lead + hit + trail;
      if (node.nodeValue !== out) node.nodeValue = out;
      origText.set(node, { orig: cur, shown: out });
    } else {
      origText.delete(node);
      if (rec && node.nodeValue !== cur) node.nodeValue = cur;
    }
  }
  function doAttrs(el) {
    if (!el.hasAttribute) return;
    ATTRS.forEach(function (a) {
      if (!el.hasAttribute(a)) return;
      var store = origAttr.get(el) || {}, rec = store[a], cur = el.getAttribute(a);
      if (rec && cur === rec.shown) cur = rec.orig; else rec = null;
      var hit = lookup(lang, cur);
      if (hit) { if (el.getAttribute(a) !== hit) el.setAttribute(a, hit); store[a] = { orig: cur, shown: hit }; origAttr.set(el, store); }
      else { delete store[a]; if (rec && el.getAttribute(a) !== cur) el.setAttribute(a, cur); }
    });
  }
  function walk(root) {
    if (!root || skip(root)) return;
    if (root.nodeType === 3) { doText(root); return; }
    if (root.nodeType !== 1) return;
    doAttrs(root);
    for (var c = root.firstChild; c; c = c.nextSibling) walk(c);
  }
  function apply() {
    document.documentElement.setAttribute('lang', lang);
    walk(document.body);
  }
  function revertAll() {
    var saved = lang; lang = 'en'; walk(document.body); lang = saved;
  }
  function set(next) {
    if (!T[next] && next !== 'en') next = 'en';
    revertAll(); lang = next;
    try { localStorage.setItem(KEY, next); } catch (e) { /* the choice just is not remembered */ }
    apply();
    var sel = document.getElementById('lang-select'); if (sel && sel.value !== next) sel.value = next;
    document.dispatchEvent(new CustomEvent('virasat:lang', { detail: next }));      // pages that build their own counts redraw them
  }
  function schedule() {
    if (pending || lang === 'en') return;
    pending = true;
    requestAnimationFrame(function () { pending = false; apply(); });
  }
  function init() {
    var saved = 'en';
    try { saved = localStorage.getItem(KEY) || 'en'; } catch (e) { /* default English */ }
    lang = T[saved] ? saved : 'en';
    new MutationObserver(schedule).observe(document.body, { childList: true, subtree: true, characterData: true });
    if (lang !== 'en') { apply(); document.dispatchEvent(new CustomEvent('virasat:lang', { detail: lang })); }
    var sel = document.getElementById('lang-select');
    if (sel) { sel.value = lang; sel.addEventListener('change', function () { set(sel.value); }); }
  }
  window.VirasatI18n = { set: set, apply: apply, count: count, get: function () { return lang; } };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
