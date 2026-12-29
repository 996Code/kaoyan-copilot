-- question_groups
-- 由 scripts/export_data_sql.py 生成；导入见同目录 README.md。
-- 幂等：ON CONFLICT DO NOTHING。

INSERT INTO question_groups (id, module_id, year, title, material, material_format, material_image, options, extra, created_at, updated_at) VALUES
  (1, 1, 2010, NULL, 'The outbreak of swine flu that was first detected in Mexico was declared a global epidemic on June 11, 2009. It is the first worldwide epidemic {{1}} by the World Health Organization in 41 years.

The heightened alert {{2}} an emergency meeting with flu experts in Geneva that assembled after a sharp rise in cases in Australia, and rising {{3}} in Britain, Japan, Chile and elsewhere.

But the epidemic is “ {{4}} ” in severity, according to Margaret Chan, the organization’s director general, {{5}} the overwhelming majority of patients experiencing only mild symptoms and a full recovery, often in the {{6}} of any medical treatment.

The outbreak came to global {{7}} in late April 2009, when Mexican authorities noted an unusually large number of hospitalizations and deaths {{8}} healthy adults. As much of Mexico City shut down at the height of a panic, cases began to {{9}} in New York City, the southwestern United States and around the world.

In the United States, new cases seemed to fade {{10}} warmer weather arrived. But in late September 2009, officials reported there was {{11}} flu activity in almost every state and that virtually all the {{12}} tested are the new swine flu, also known as (A) H1N1, not seasonal flu. In the U.S., it has {{13}} more than one million people, and caused more than 600 deaths and more than 6,000 hospitalizations.

Federal health officials {{14}} Tamiflu for children from the national stockpile and began {{15}} orders from the states for the new swine flu vaccine. The new vaccine, which is different from the annual flu vaccine, is {{16}} ahead of expectations. More than three million doses were to be made available in early October 2009, though most of those {{17}} doses were of the FluMist nasal spray type, which is not {{18}} for pregnant women, people over 50 or those with breathing difficulties, heart disease or several other {{19}}. But it was still possible to vaccinate people in other high-risk groups: health care workers, people {{20}} infants and healthy young people.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (2, 2, 2010, 'Text 1', 'The longest bull run in a century of art-market history ended on a dramatic note with a sale of 56 works by Damien Hirst, Beautiful Inside My Head Forever, at Sotheby’s in London on September 15th 2008. All but two pieces sold, fetching more than £70m, a record for a sale by a single artist. It was a last victory. As the auctioneer called out bids, in New York one of the oldest banks on Wall Street, Lehman Brothers, filed for bankruptcy.

The world art market had already been losing momentum for a while after rising bewilderingly since 2003. At its peak in 2007 it was worth some $65 billion, reckons Clare McAndrew, founder of Arts Economics, a research firm – double the figure five years earlier. Since then it may have come down to $50 billion. But the market generates interest far beyond its size because it brings together great wealth, enormous egos, greed, passion and controversy in a way matched by few other industries.

In the weeks and months that followed Mr. Hirst’s sale, spending of any sort became deeply unfashionable. In the art world that meant collectors stayed away from galleries and salerooms. Sales of contemporary art fell by two-thirds, and in the most overheated sector, they were down by nearly 90% in the year to November 2008. Within weeks the world’s two biggest auction houses, Sotheby’s and Christie’s, had to pay out nearly $200m in guarantees to clients who had placed works for sale with them.

The current downturn in the art market is the worst since the Japanese stopped buying Impressionists at the end of 1989. This time experts reckon that prices are about 40% down on their peak on average, though some have been far more fluctuant. But Edward Dolman, Christie’s chief executive, says: “I’m pretty confident we’re at the bottom.”

What makes this slump different from the last, he says, is that there are still buyers in the market. Almost everyone who was interviewed for this special report said that the biggest problem at the moment is not a lack of demand but a lack of good work to sell. The three Ds – death, debt and divorce – still deliver works of art to the market. But anyone who does not have to sell is keeping away, waiting for confidence to return.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (3, 2, 2010, 'Text 2', 'I was addressing a small gathering in a suburban Virginia living room – a women’s group that had invited men to join them. Throughout the evening, one man had been particularly talkative, frequently offering ideas and anecdotes, while his wife sat silently beside him on the couch. Toward the end of the evening, I commented that women frequently complain that their husbands don’t talk to them. This man quickly nodded in agreement. He gestured toward his wife and said, “She’s the talker in our family.” The room burst into laughter; the man looked puzzled and hurt. “It’s true,” he explained. “When I come home from work I have nothing to say. If she didn’t keep the conversation going, we’d spend the whole evening insilence.”

This episode crystallizes the irony that although American men tend to talk more than women in public situations, they often talk less at home. And this pattern is wreaking havoc with marriage.

The pattern was observed by political scientist Andrew Hacker in the late 1970s. Sociologist Catherine Kohler Riessman reports in her new book Divorce Talk that most of the women she interviewed – but only a few of the men – gave lack of communication as the reason for their divorces. Given the current divorce rate of nearly 50 percent, that amounts to millions of cases in the United States every year – a virtual epidemic of failed conversation.

In my own research, complaints from women about their husbands most often focused not on tangible inequities such as having given up the chance for a career to accompany a husband to his, or doing far more than their share of daily life-support work like cleaning, cooking and social arrangements. Instead, they focused on communication: “He doesn’t listen to me.” “He doesn’t talk to me.” I found, as Hacker observed years before, that most wives want their husbands to be, first and foremost, conversational partners, but few husbands share this expectation of their wives.

In short, the image that best represents the current crisis is the stereotypical cartoon scene of a man sitting at the breakfast table with a newspaper held up in front of his face, while a woman glares at the back of it, wanting to talk.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (4, 2, 2010, 'Text 3', 'Over the past decade, many companies had perfected the art of creating automatic behaviors – habits – among consumers. These habits have helped companies earn billions of dollars when customers eat snacks or wipe counters almost without thinking, often in response to a carefully designed set of daily cues.

“There are fundamental public health problems, like dirty hands instead of a soap habit, that remain killers only because we can’t figure out how to change people’s habits,” said Dr. Curtis, the director of the Hygiene Center at the London School of Hygiene & Tropical Medicine. “We wanted to learn from private industry how to create new behaviors that happen automatically.”

The companies that Dr. Curtis turned to – Procter & Gamble, Colgate- Palmolive and Unilever – had invested hundreds of millions of dollars finding the subtle cues in consumers’ lives that corporations could use to introduce new routines.

If you look hard enough, you’ll find that many of the products we use every day – chewing gums, skin moisturizers, disinfecting wipes, air fresheners, water purifiers, health snacks, teeth whiteners, fabric softeners, vitamins – are results of manufactured habits. A century ago, few people regularly brushed their teeth multiple times a day. Today, because of shrewd advertising and public health campaigns, many Americans habitually give their pearly whites a cavity-preventing scrub twice a day, often with Colgate, Crest or one of the other brands.

A few decades ago, many people didn’t drink water outside of a meal. Then beverage companies started bottling the production of far-off springs, and now office workers unthinkingly sip bottled water all day long. Chewing gum, once bought primarily by adolescent boys, is now featured in commercials as a breath freshener and teeth cleanser for use after a meal. Skin moisturizers are advertised as part of morning beauty rituals, slipped in between hair brushing and putting on makeup.

“Our products succeed when they become part of daily or weekly patterns,” said Carol Berning, a consumer psychologist who recently retired from Procter & Gamble, the company that sold $76 billion of Tide, Crest and other products last year. “Creating positive habits is a huge part of improving our consumers’ lives, and it’s essential to making new products commercially viable.”

Through experiments and observation, social scientists like Dr. Berning have learned that there is power in tying certain behaviors to habitual cues through ruthless advertising. As this new science of habit has emerged, controversies have erupted when the tactics have been used to sell questionable beauty creams or unhealthy foods.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (5, 2, 2010, 'Text 4', 'Many Americans regard the jury system as a concrete expression of crucial democratic values, including the principles that all citizens who meet minimal qualifications of age and literacy are equally competent to serve on juries; that jurors should be selected randomly from a representative cross section of the community; that no citizen should be denied the right to serve on a jury on account of race, religion, sex, or national origin; that defendants are entitled to trial by their peers; and that verdicts should represent the conscience of the community and not just the letter of the law. The jury is also said to be the best surviving example of direct rather than representative democracy. In a direct democracy, citizens take turns governing themselves, rather than electing representatives to govern for them.

But as recently as in 1968, jury selection procedures conflicted with these democratic ideals. In some states, for example, jury duty was limited to persons of supposedly superior intelligence, education, and moral character. Although the Supreme Court of the United States had prohibited intentional racial discrimination in jury selection as early as the 1880 case of Strauder v. West Virginia, the practice of selecting so-called elite or blue-ribbon juries provided a convenient way around this and other antidiscrimination laws.

The system also failed to regularly include women on juries until the mid-20th century. Although women first served on state juries in Utah in 1898, it was not until the 1940s that a majority of states made women eligible for jury duty. Even then several states automatically exempted women from jury duty unless they personally asked to have their names included on the jury list. This practice was justified by the claim that women were needed at home, and it kept juries unrepresentative of women through the 1960s.

In 1968, the Congress of the United States passed the Jury Selection and Service Act, ushering in a new era of democratic reforms for the jury. This law abolished special educational requirements for federal jurors and required them to be selected at random from a cross section of the entire community. In the landmark 1975 decision Taylor v. Louisiana, the Supreme Court extended the requirement that juries be representative of all parts of the community to the state level. The Taylor decision also declared sex discrimination in jury selection to be unconstitutional and ordered states to use the same procedures for selecting male and female jurors.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (6, 2, 2010, NULL, 'Copying Birds May Save Aircraft Fuel

Both Boeing and Airbus have trumpeted the efficiency of their newest aircraft, the 787 and A350 respectively. Their clever designs and lightweight composites certainly make a difference. But a group of researchers at Stanford University, led by Ilan Kroo, has suggested that airlines could take a more naturalistic approach to cutting jet-fuel use and it would not require them to buy new aircraft.

The answer, says Dr. Kroo, lies with birds. Since 1914, scientists have known that birds flying in formation – a V-shape – expend less energy. The air flowing over a bird’s wings curls upwards behind the wingtips, a phenomenon known as upwash. Other birds flying in the upwash experience reduced drag, and spend less energy propelling themselves. Peter Lissaman, an aeronautics expert who was formerly at Caltech and the University of Southern California, has suggested that a formation of 25 birds might enjoy a range increase of 71%.

When applied to aircraft, the principles are not substantially different. Dr. Kroo and his team modeled what would happen if three passenger jets departing from Los Angeles, San Francisco and Las Vegas were to assemble over Utah, assume an inverted V-formation, occasionally change places so all could have a turn in the most favourable positions, and proceed to London. They found that the aircraft consumed as much as 15% less fuel (coupled with a reduction in carbon-dioxide output). Nitrogen-oxide emissions during the cruising portions of the flight fell by around a quarter.

There are, of course, knots to be worked out. One consideration is safety, or at least the perception of it. Would passengers feel comfortable travelling in companion? Dr. Kroo points out that the aircraft could be separated by several nautical miles, and would not be in the intimate groupings favoured by display teams like the Red Arrows. A passenger peering out of the window might not even see the other planes. Whether the separation distances involved would satisfy air-traffic-control regulations is another matter, although a working group at the International Civil Aviation Organisation has included the possibility of formation flying in a blueprint for new operational guidelines.

It remains to be seen how weather conditions affect the air flows that make formation flight more efficient. In zones of increased turbulence, the planes’ wakes will decay more quickly and the effect will diminish. Dr. Kroo says this is one of the areas his team will investigate further. It might also be hard for airlines to co-ordinate the departure times and destinations of passenger aircraft in a way that would allow them to gain from formation flight. Cargo aircraft, in contrast, might be easier to reschedule, as might routine military flights.

As it happens, America’s armed forces are on the case already. Earlier this year the country’s Defence Advanced Research Projects Agency announced plans to pay Boeing to investigate formation flight, though the programme has yet to begin. There are reports that some military aircraft flew in formation when they were low on fuel during the Second World War, but Dr. Lissaman says they are unsubstantiated. “My father was an RAF pilot and my cousin the skipper of a Lancaster lost over Berlin,” he adds. So he should know.', 'text', NULL, NULL, '{"gtype": "matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (7, 3, 2010, NULL, '“Sustainability” has become a popular word these days, but to Ted Ning, the concept will always have personal meaning. Having endured a painful period of unsustainability in his own life made it clear to him that sustainability-oriented values must be expressed through everyday action and choice.

Ning recalls spending a confusing year in the late 1990s selling insurance. He’d been through the dot-com boom and burst and, desperate for a job, signed on with a Boulder agency.

It didn’t go well. “It was a really bad move because that’s not my passion,” says Ning, whose dilemma about the job translated, predictably, into a lack of sales. “I was miserable. I had so much anxiety that I would wake up in the middle of the night and stare at the ceiling. I had no money and needed the job. Everyone said, ‘Just wait, you’ll turn the corner, give it some time.’”', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (8, 4, 2010, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (9, 4, 2010, NULL, NULL, 'text', 'en2/2010-2/2010-2-q48.jpg', NULL, '{"gtype": "writing", "images": ["assets/2010-2-q48.jpg"]}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (10, 1, 2011, NULL, 'The Internet affords anonymity to its users, a blessing to privacy and freedom of speech. But that very anonymity is also behind the explosion of cyber-crime that has {{1}} across the Web.

Can privacy be preserved {{2}} bringing safety and security to a world that seems increasingly {{3}}?

Last month, Howard Schmidt, the nation’s cyber-czar, offered the federal government a {{4}} to make the Web a safer place – a “voluntary trusted identity” system that would be the high-tech {{5}} of a physical key, a fingerprint and a photo ID card, all rolled {{6}} one. The system might use a smart identity card, or a digital credential {{7}} to a specific computer, and would authenticate users at a range of online services.

The idea is to {{8}} a federation of private online identity systems. Users could {{9}} which system to join, and only registered users whose identities have been authenticated could navigate those systems. The approach contrasts with one that would require an Internet driver’s license {{10}} by the government.

Google and Microsoft are among companies that already have these “single sign-on” systems that make it possible for users to {{11}} just once but use many different services.

{{12}}, the approach would create a “walled garden” in cyberspace, with safe “neighborhoods” and bright “streetlights” to establish a sense of a {{13}} community.

Mr. Schmidt described it as a “voluntary ecosystem” in which “individuals and organizations can complete online transactions with {{14}}, trusting the identities of each other and the identities of the infrastructure {{15}} which the transaction runs.”

Still, the administration’s plan has {{16}} privacy rights activists. Some applaud the approach; others are concerned. It seems clear that such a scheme is an initiative push toward what would {{17}} be a compulsory Internet “driver’s license” mentality.

The plan has also been greeted with {{18}} by some computer security experts, who worry that the “voluntary ecosystem” envisioned by Mr. Schmidt would still leave much of the Internet {{19}}. They argue that all Internet users should be {{20}} to register and identify themselves, in the same way that drivers must be licensed to drive on public roads.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (11, 2, 2011, 'Text 1', 'Ruth Simmons joined Goldman Sachs’s board as an outside director in January 2000; a year later she became president of Brown University. For the rest of the decade she apparently managed both roles without attracting much criticism. But by the end of 2009 Ms. Simmons was under fire for having sat on Goldman’s compensation committee; how could she have let those enormous bonus payouts pass unremarked? By February the next year Ms. Simmons had left the board. The position was just taking up too much time, she said.

Outside directors are supposed to serve as helpful, yet less biased, advisers on a firm’s board. Having made their wealth and their reputations elsewhere, they presumably have enough independence to disagree with the chief executive’s proposals. If the sky, and the share price is falling, outside directors should be able to give advice based on having weathered their own crises.

The researchers from Ohio University used a database that covered more than 10,000 firms and more than 64,000 different directors between 1989 and 2004. Then they simply checked which directors stayed from one proxy statement to the next. The most likely reason for departing a board was age, so the researchers concentrated on those “surprise” disappearances by directors under the age of 70. They found that after a surprise departure, the probability that the company will subsequently have to restate earnings increases by nearly 20%. The likelihood of being named in a federal class-action lawsuit also increases, and the stock is likely to perform worse. The effect tended to be larger for larger firms. Although a correlation between them leaving and subsequent bad performance at the firm is suggestive, it does not mean that such directors are always jumping off a sinking ship. Often they “trade up,” leaving riskier, smaller firms for larger and more stable firms.

But the researchers believe that outside directors have an easier time of avoiding a blow to their reputations if they leave a firm before bad news breaks, even if a review of history shows they were on the board at the time any wrongdoing occurred. Firms who want to keep their outside directors through tough times may have to create incentives. Otherwise outside directors will follow the example of Ms. Simmons, once again very popular on campus.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (12, 2, 2011, 'Text 2', 'Whatever happened to the death of newspapers? A year ago the end seemed near. The recession threatened to remove the advertising and readers that had not already fled to the internet. Newspapers like the San Francisco Chronicle were chronicling their own doom. America’s Federal Trade Commission launched a round of talks about how to save newspapers. Should they become charitable corporations? Should the state subsidize them? It will hold another meeting soon. But the discussions now seem out of date.

In much of the world there is little sign of crisis. German and Brazilian papers have shrugged off the recession. Even American newspapers, which inhabit the most troubled corner of the global industry, have not only survived but often returned to profit. Not the 20% profit margins that were routine a few years ago, but profit all the same.

It has not been much fun. Many papers stayed afloat by pushing journalists overboard. The American Society of News Editors reckons that 13,500 newsroom jobs have gone since 2007. Readers are paying more for slimmer products. Some papers even had the nerve to refuse delivery to distant suburbs. Yet these desperate measures have proved the right ones and, sadly for many journalists, they can be pushed further.

Newspapers are becoming more balanced businesses, with a healthier mix of revenues from readers and advertisers. American papers have long been highly unusual in their reliance on ads. Fully 87% of their revenues came from advertising in 2008, according to the Organization for Economic Cooperation & Development (OECD). In Japan the proportion is 35%. Not surprisingly, Japanese newspapers are much more stable.

The whirlwind that swept through newsrooms harmed everybody, but much of the damage has been concentrated in areas where newspapers are least distinctive. Car and film reviewers have gone. So have science and general business reporters. Foreign bureaus have been savagely cut off. Newspapers are less complete as a result. But completeness is no longer a virtue in the newspaper business.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (13, 2, 2011, 'Text 3', 'We tend to think of the decades immediately following World War II as a time of prosperity and growth, with soldiers returning home by the millions, going off to college on the G. I. Bill and lining up at the marriage bureaus.

But when it came to their houses, it was a time of common sense and a belief that less could truly be more. During the Depression and the war, Americans had learned to live with less, and that restraint, in combination with the postwar confidence in the future, made small, efficient housing positively stylish.

Economic condition was only a stimulus for the trend toward efficient living. The phrase “less is more” was actually first popularized by a German, the architect Ludwig Mies van der Rohe, who like other people associated with the Bauhaus, a school of design, emigrated to the United States before World War II and took up posts at American architecture schools. These designers came to exert enormous influence on the course of American architecture, but none more so than Mies.

Mies’s signature phrase means that less decoration, properly organized, has more impact than a lot. Elegance, he believed, did not derive from abundance. Like other modern architects, he employed metal, glass and laminated wood – materials that we take for granted today but that in the 1940s symbolized the future. Mies’s sophisticated presentation masked the fact that the spaces he designed were small and efficient, rather than big and often empty.

The apartments in the elegant towers Mies built on Chicago’s Lake Shore Drive, for example, were smaller – two-bedroom units under 1,000 square feet – than those in their older neighbors along the city’s Gold Coast. But they were popular because of their airy glass walls, the views they afforded and the elegance of the buildings’ details and proportions, the architectural equivalent of the abstract art so popular at the time.

The trend toward “less” was not entirely foreign. In the 1930s Frank Lloyd Wright started building more modest and efficient houses – usually around 1,200 square feet – than the spreading two-story ones he had designed in the 1890s and the early 20th century.

The “Case Study Houses” commissioned from talented modern architects by California Arts & Architecture magazine between 1945 and 1962 were yet another homegrown influence on the “less is more” trend. Aesthetic effect came from the landscape, new materials and forthright detailing. In his Case Study House, Ralph Rapson may have mispredicted just how the mechanical revolution would impact everyday life – few American families acquired helicopters, though most eventually got clothes dryers – but his belief that self-sufficiency was both desirable and inevitable was widely shared.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (14, 2, 2011, 'Text 4', 'Will the European Union make it? The question would have sounded strange not long ago. Now even the project’s greatest cheerleaders talk of a continent facing a “Bermuda triangle” of debt, population decline and lower growth.

As well as those chronic problems, the EU faces an acute crisis in its economic core, the 16 countries that use the single currency. Markets have lost faith that the euro zone’s economies, weaker or stronger, will one day converge thanks to the discipline of sharing a single currency, which denies uncompetitive members the quick fix of devaluation.

Yet the debate about how to save Europe’s single currency from disintegration is stuck. It is stuck because the euro zone’s dominant powers, France and Germany, agree on the need for greater harmonisation within the euro zone, but disagree about what to harmonise.

Germany thinks the euro must be saved by stricter rules on borrowing, spending and competitiveness, backed by quasi-automatic sanctions for governments that do not obey. These might include threats to freeze EU funds for poorer regions and EU mega-projects, and even the suspension of a country’s voting rights in EU ministerial councils. It insists that economic co-ordination should involve all 27 members of the EU club, among whom there is a small majority for free-market liberalism and economic rigour; in the inner core alone, Germany fears, a small majority favour French interference.

A “southern” camp headed by France wants something different: “European economic government” within an inner core of euro-zone members. Translated, that means politicians intervening in monetary policy and a system of redistribution from richer to poorer members, via cheaper borrowing for governments through common Eurobonds or complete fiscal transfers. Finally, figures close to the Franch government have murmured, euro-zone members should agree to some fiscal and social harmonisation: e.g., curbing competition in corporate-tax rates or labour costs.

It is too soon to write off the EU. It remains the world’s largest trading block. At its best, the European project is remarkably liberal: built around a single market of 27 rich and poor countries, its internal borders are far more open to goods, capital and labour than any comparable trading area. It is an ambitious attempt to blunt the sharpest edges of globalisation, and make capitalism benign.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (15, 2, 2011, NULL, 'Leading doctors today weigh in on the debate over the government’s role in promoting public health by demanding that ministers impose “fat taxes” on unhealthy food and introduce cigarette-style warnings to children about the dangers of a poor diet.

The demands follow comments made last week by the health secretary, Andrew Lansley, who insisted the government could not force people to make healthy choices and promised to free businesses from public health regulations.

But senior medical figures want to stop fast-food outlets opening near schools, restrict advertising of products high in fat, salt or sugar, and limit sponsorship of sports events by fast-food producers such as McDonald’s.

They argue that government action is necessary to curb Britain’s addiction to unhealthy food and help halt spiraling rates of obesity, diabetes and heart disease. Professor Terence Stephenson, president of the Royal College of Paediatrics and Child Health, said that the consumption of unhealthy food should be seen to be just as damaging as somking or excessive drinking.

“Thirty years ago, it would have been inconceivable to have imagined a ban on smoking in the workplace or in pubs, and yet that is what we have now. Are we willing to be just as courageous in respect of obesity? I would suggest that we should be,” said the leader of the UK’s children’s doctors.

Lansley has alarmed health campaigners by suggesting he wants industry rather than government to take the lead. He said that manufacturers of crisps and candies could play a central role in the Change4Life campaign, the centrepiece of government efforts to boost healthy eating and fitness. He has also criticised the celebrity chef Jamie Oliver’s high-profile attempt to improve school lunches in England as an example of how “lecturing” people was not the best way to change their behaviour.

Stephenson suggested potential restrictions could include banning TV advertisements for foods high in fat, salt or sugar before 9 pm and limiting them on billboards or in cinemas. “If we were really bold, we might even begin to think of high-calorie fast food in the same way as cigarettes – by setting strict limits on advertising, product placement and sponsorship of sports events,” he said.

Such a move could affect firms such as McDonald’s, which sponsors the youth coaching scheme run by the Football Association. Fast-food chains should also stop offering “inducements” such as toys, cute animals and mobile phone credit to lure young customers, Stephenson said.

Professor Dinesh Bhugra, president of the Royal College of Psychiatrists, said: “If children are taught about the impact that food has on their growth, and that some things can harm, at least information is available up front.”

He also urged councils to impose “fast-food-free zones” around schools and hospitals – areas within which takeaways cannot open.

A Department of Health spokesperson said: “We need to create a new vision for public health where all of society works together to get healthy and live longer. This includes creating a new ‘responsibility deal’ with business, built on social responsibility, not state regulation. Later this year, we will publish a white paper setting out exactly how we will achieve this.”

The food industry will be alarmed that such senior doctors back such radical moves, especially the call to use some of the tough tactics that have been deployed against smoking over the last decade.', 'text', NULL, '{"A": "“fat taxes” should be imposed on fast-food producers such as McDonald’s.", "B": "the government should ban fast-food outlets in the neighborhood of schools.", "C": "“lecturing” was an effective way to improve school lunches in England.", "D": "cigar ette-style warnings should be in troduced to children about the dangers of a poor diet.", "E": "the producers of crisps and candies could contribute significantly to the Change4Life campaign.", "F": "parents should set good examples for their children by keeping a healthy diet at home.", "G": "the government should strengthen the sense of responsibility among businesses."}'::jsonb, '{"gtype": "matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (16, 3, 2011, NULL, 'Who would have thought that, globally, the IT industry produces about the same volume of greenhouse gases as the world’s airlines do – roughly 2 percent of all CO2 emissions?

Many everyday tasks take a surprising toll on the environment. A Google search can leak between 0.2 and 7.0 grams of CO2, depending on how many attempts are needed to get the “right” answer. To deliver results to its users quickly, then, Google has to maintain vast data centres around the world, packed with powerful computers. While producing large quantities of CO2, these computers emit a great deal of heat, so the centres need to be well air-conditioned, which uses even more energy.

However, Google and other big tech providers monitor their efficiency closely and make improvements. Monitoring is the first step on the road to reduction, but there is much more to be done, and not just by big companies.', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (17, 4, 2011, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (18, 4, 2011, NULL, NULL, 'text', 'en2/2011-2/2011-2-q48.jpg', NULL, '{"gtype": "writing", "images": ["assets/2011-2-q48.jpg"]}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (19, 1, 2012, NULL, 'Millions of Americans and foreigners see G.I. Joe as a mindless war toy, the symbol of American military adventurism, but that’s not how it used to be. To the men and women who {{1}} in World War Ⅱ and the people they liberated, the G.I. was the {{2}} man grown into hero, the poor farm kid torn away from his home, the guy who {{3}} all the burdens of battle, who slept in cold foxholes, who went without the {{4}} of food and shelter, who stuck it out and drove back the Nazi reign of murder. This was not a volunteer soldier, not someone well paid, {{5}} an average guy, up {{6}} the best trained, best equipped, fiercest, most brutal enemies seen in centuries.

His name isn’t much. G.I. is just a military abbreviation {{7}} Government Issue, and it was on all of the articles {{8}} to soldiers. And Joe? A common name for a guy who never {{9}} it to the top. Joe Blow, Joe Palooka, Joe Magrac...a working class name. The United States has {{10}} had a president or vice-president or secretary of state Joe.

G.I. Joe had a {{11}} career fighting German, Japanese, and Korean troops. He appears as a character, or a {{12}} of American personalities, in the 1945 movie The Story of G.I. Joe, based on the last days of war correspondent Ernie Pyle. Some of the soldiers Pyle {{13}} portrayed themselves in the film. Pyle was famous for covering the {{14}} side of the war, writing about the dirt-snow-and-mud soldiers, not how many miles were {{15}} or what towns were captured or liberated. His reports {{16}} the “Willie” cartoons of famed Stars and Stripes artist Bill Maulden. Boh men {{17}} the dirt and exhaustion of war, the {{18}} of civilization that the soldiers shared with each other and the civilians: coffee, tobacco, whiskey, shelter, sleep. {{19}} Egypt, France, and a dozen more countries, G.I. Joe was any American soldier, {{20}} the most important person in their lives.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (20, 2, 2012, 'Text 1', 'Homework has never been terribly popular with students and even many parents, but in recent years it has been particularly scorned. School districts across the country, most recently Los Angeles Unified, are revising their thinking on this educational ritual. Unfortunately, L.A. Unified has produced an inflexible policy which mandates that with the exception of some advanced courses, homework may no longer count for more than 10% of a student’s academic grade.

This rule is meant to address the difficulty that students from impoverished or chaotic homes might have in completing their homework. But the policy is unclear and contradictory. Certainly, no homework should be assigned that students cannot complete on their own or that they cannot do without expensive equipment. But if the district is essentially giving a pass to students who do not do their homework because of complicated family lives, it is going riskily close to the implication that standards need to be lowered for poor children.

District administrators say that homework will still be a part of schooling; teachers are allowed to assign as much of it as they want. But with homework counting for no more than 10% of their grades, students can easily skip half their homework and see very little difference on their report cards. Some students might do well on state tests without completing their homework, but what about the students who performed well on the tests and did their homework? It is quite possible that the homework helped. Yet rather than empowering teachers to find what works best for their students, the policy imposes a flat, across-the-board rule.

At the same time, the policy addresses none of the truly thorny questions about homework. If the district finds homework to be unimportant to its students’ academic achievement, it should move to reduce or eliminate the assignments, not make them count for almost nothing. Conversely, if homework matters, it should account for a significant portion of the grade. Meanwhile, this policy does nothing to ensure that the homework students receive is meaningful or appropriate to their age and the subject, or that teachers are not assigning more than they are willing to review and correct.

The homework rules should be put on hold while the school board, which is responsible for setting educational policy, looks into the matter and conducts public hearings. It is not too late for L.A. Unified to do homework right.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (21, 2, 2012, 'Text 2', 'Pretty in pink: adult women do not remember being so obsessed with the colour, yet it is pervasive in our young girls’ lives. It is not that pink is intrinsically bad, but it is such a tiny slice of the rainbow and, though it may celebrate girlhood in one way, it also repeatedly and firmly fuses girls’ identity to appearance. Then it presents that connection, even among two-year-olds, between girls as not only innocent but as evidence of innocence. Looking around, I despaired at the singular lack of imagination about girls’ lives and interests.

Girls’ attraction to pink may seem unavoidable, somehow encoded in their DNA, but according to Jo Paoletti, an associate professor of American Studies, it is not. Children were not colour-coded at all until the early 20th century: in the era before domestic washing machines all babies wore white as a practical matter, since the only way of getting clothes clean was to boil them. What’s more, both boys and girls wore what were thought of as gender-neutral dresses. When nursery colours were introduced, pink was actually considered the more masculine colour, a pastel version of red, which was associated with strength. Blue, with its intimations of the Virgin Mary, constancy and faithfulness, symbolised femininity. It was not until the mid-1980s, when amplifying age and sex differences became a dominant children’s marketing strategy, that pink fully came into its own, when it began to seem inherently attractive to girls, part of what defined them as female, at least for the first few critical years.

I had not realised how profoundly marketing trends dictated our perception of what is natural to kids, including our core beliefs about their psychological development. Take the toddler. I assumed that phase was something experts developed after years of research into children’s behaviour: wrong. Turns out, according to Daniel Cook, a historian of childhood consumerism, it was popularised as a marketing trick by clothing manufacturers in the 1930s.

Trade publications counselled department stores that, in order to increase sales, they should create a “third stepping stone” between infant wear and older kids’ clothes. It was only after “toddler” became a common shoppers’ term that it evolved into a broadly accepted developmental stage. Splitting kids, or adults, into ever-tinier categories has proved a sure-fire way to boost profits. And one of the easiest ways to segment a market is to magnify gender differences – or invent them where they did not previously exist.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (22, 2, 2012, 'Text 3', 'In 2010, a federal judge shook America’s biotech industry to its core. Companies had won patents for isolated DNA for decades – by 2005 some 20% of human genes were patented. But in March 2010 a judge ruled that genes were unpatentable. Executives were violently agitated. The Biotechnology Industry Organisation (BIO), a trade group, assured members that this was just a “preliminary step” in a longer battle.

On July 29th they were relieved, at least temporarily. A federal appeals court overturned the prior decision, ruling that Myriad Genetics could indeed hold patents to two genes that help forecast a woman’s risk of breast cancer. The chief executive of Myriad, a company in Utah, said the ruling was a blessing to firms and patients alike.

But as companies continue their attempts at personalised medicine, the courts will remain rather busy. The Myriad case itself is probably not over. Critics make three main arguments against gene patents: a gene is a product of nature, so it may not be patented; gene patents suppress innovation rather than reward it; and patents’ monopolies restrict access to genetic tests such as Myriad’s. A growing number seem to agree. Last year a federal task-force urged reform for patents related to genetic tests. In October the Department of Justice filed a brief in the Myriad case, arguing that an isolated DNA molecule “is no less a product of nature…than are cotton fibres that have been separated from cotton seeds.”

Despite the appeals court’s decision, big questions remain unanswered. For example, it is unclear whether the sequencing of a whole genome violates the patents of individual genes within it. The case may yet reach the Supreme Court.

As the industry advances, however, other suits may have an even greater impact. Companies are unlikely to file many more patents for human DNA molecules – most are already patented or in the public domain. Firms are now studying how genes interact, looking for correlations that might be used to determine the causes of disease or predict a drug’s efficacy. Companies are eager to win patents for “connecting the dots,” explains Hans Sauer, a lawyer for the BIO.

Their success may be determined by a suit related to this issue, brought by the Mayo Clinic, which the Supreme Court will hear in its next term. The BIO recently held a convention which included sessions to coach lawyers on the shifting landscape for patents. Each meeting was packed.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (23, 2, 2012, 'Text 4', 'The great recession may be over, but this era of high joblessness is probably beginning. Before it ends, it will likely change the life course and character of a generation of young adults. And ultimately, it is likely to reshape our politics, our culture, and the character of our society for years.

No one tries harder than the jobless to find silver linings in this national economic disaster. Many said that unemployment, while extremely painful, had improved them in some ways: they had become less materialistic and more financially prudent; they were more aware of the struggles of others. In limited respects, perhaps the recession will leave society better off. At the very least, it has awoken us from our national fever dream of easy riches and bigger houses, and put a necessary end to an era of reckless personal spending.

But for the most part, these benefits seem thin, uncertain, and far off. In The Moral Consequences of Economic Growth, the economic historian Benjamin Friedman argues that both inside and outside the U.S., lengthy periods of economic stagnation or decline have almost always left society more mean-spirited and less inclusive, and have usually stopped or reversed the advance of rights and freedoms. Anti-immigrant sentiment typically increases, as does conflict between races and classes.

Income inequality usually falls during a recession, but it has not shrunk in this one. Indeed, this period of economic weakness may reinforce class divides, and decrease opportunities to cross them – especially for young people. The research of Till Von Wachter, the economist at Columbia University, suggests that not all people graduating into a recession see their life chances dimmed: those with degrees from elite universities catch up fairly quickly to where they otherwise would have been if they had graduated in better times; it is the masses beneath them that are left behind.

In the Internet age, it is particularly easy to see the resentment that has always been hidden within American society. More difficult, in the moment, is discerning precisely how these lean times are affecting society’s character. In many respects, the U.S. was more socially tolerant entering this recession than at any time in its history, and a variety of national polls on social conflict since then have shown mixed results. We will have to wait and see exactly how these hard times will reshape our social fabric. But they certainly will reshape it, and all the more so the longer they extend.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (24, 2, 2012, NULL, '“Universal history, the history of what man has accomplished in this world, is at bottom the History of the Great Men who have worked here,” wrote the Victorian sage Thomas Carlyle. Well, not any more it is not.

Suddenly, Britain looks to have fallen out with its favorite historical form. This could be no more than a passing literary craze, but it also points to a broader truth about how we now approach the past: less concerned with learning from our forefathers and more interested in feeling their pain. Today, we want empathy, not inspiration.

From the earliest days of the Renaissance, the writing of history meant recounting the exemplary lives of great men. In 1337, Petrarch began work on his rambling writing De Viris Illustribus – On Famous Men, highlighting the virtus (or virtue) of classical heroes. Petrarch celebrated their greatness in conquering fortune and rising to the top. This was the biographical tradition which Niccolò Machiavelli turned on its head. In The Prince, he championed cunning, ruthlessness, and boldness, rather than virtue, mercy and justice, as the skills of successful leaders.

Over time, the attributes of greatness shifted. The Romantics commemorated the leading painters and authors of their day, stressing the uniqueness of the artist’s personal experience rather than public glory. By contrast, the Victorian author Samuel Smiles wrote Self -Help as a catalogue of the worthy lives of engineers, industrialists and explorers. “The valuable examples which they furnish of the power of self-help, of patient purpose, resolute working, and steadfast integrity, issuing in the formation of truly noble and manly character, exhibit,” wrote Smiles, “what it is in the power of each to accomplish for himself.” His biographies of James Watt, Richard Arkwright and Josiah Wedgwood were held up as beacons to guide the working man through his difficult life.

This was all a bit bourgeois for Thomas Carlyle, who focused his biographies on the truly heroic lives of Martin Luther, Oliver Cromwell and Napoleon Bonaparte. These epochal figures represented lives hard to imitate, but to be acknowledged as possessing higher authority than mere mortals.

Not everyone was convinced by such bombast. “The history of all hitherto existing society is the history of class struggles,” wrote Marx and Engels in The Communist Manifesto. For them, history did nothing, it possessed no immense wealth nor waged battles: “It is man, real, living man who does all that.” And history should be the story of the masses and their record of struggle, As such, it needed to appreciate the economic realities, the social contexts and power relations in which each epoch stood. For: “Men make their own history, but they do not make it just as they please; they do not make it under circumstances chosen by themselves, but under circumstances directly found, given and transmitted from the past.”

This was the tradition which revolutionised our appreciation of the past. In place of Thomas Carlyle, Britain nurtured Christopher Hill, EP Thompson and Eric Hobsbawm. History from below stood alongside biographies of great men. Whole new realms of understanding – from gender to race to cultural studies – were opened up as scholars unpicked the multiplicity of lost societies. And it transformed public history too: downstairs became just as fascinating as upstairs.', 'text', NULL, '{"A": "emphasized the virtue of classical heroes.", "B": "highlighted the public glory of the leading artists.", "C": "focused on epochal figures whose lives were hard to imitate.", "D": "opened up new realms of understanding the great men in history.", "E": "held that history should be the story of the masses and their record of struggle.", "F": "dismissed virtue as unnecessary for successful leaders.", "G": "depicted the worthy lives of engineers, industrialists and explorers."}'::jsonb, '{"gtype": "matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (25, 3, 2012, NULL, 'When people in developing countries worry about migration, they are usually concerned at the prospect of their best and brightest departure to Silicon Valley or to hospitals and universities in the developed world. These are the kind of workers that countries like Britain, Canada and Australia try to attract by using immigration rules that privilege college graduates.

Lots of studies have found that well-educated people from developing countries are particularly likely to emigrate. A big survey of Indian households in 2004 found that nearly 40% of emigrants had more than a high-school education, compared with around 3.3% of all Indians over the age 25. This “brain drain” has long bothered policymakers in poor countries. They fear that it hurts their economies, depriving them of much-needed skilled workers who could have taught at their universities, worked in their hospitals and come up with clever new products for their factories to make.', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (26, 4, 2012, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (27, 4, 2012, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (28, 1, 2013, NULL, 'Given the advantages of electronic money, you might think that we would move quickly to the cashless society in which all payments are made electronically. {{1}}, a true cashless society is probably not around the corner. Indeed, predictions have been {{2}} for two decades but have not yet come to fruition. For example, Business Week predicted in 1975 that electronic means of payment would soon “revolutionize the very {{3}} of money itself,” only to {{4}} itself several years later. Why has the movement to a cashless society been so {{5}} in coming?

Although electronic means of payment may be more efficient than a payments system based on paper, several factors work {{6}} the disappearance of the paper system. First, it is very {{7}} to set up the computer, card reader, and telecommunications networks necessary to make electronic money the {{8}} form of payment. Second, paper checks have the advantage that they {{9}} receipts, something that many consumers are unwilling to {{10}}. Third, the use of paper checks gives consumers several days of “float” – it takes several days {{11}} a check is cashed and funds are {{12}} from the issuer’s account, which means that the writer of the check can earn interest on the funds in the meantime. {{13}} electronic payments arc immediate, they eliminate the float for the consumer.

Fourth, electronic means of payment may {{14}} security and privacy concerns. We often hear media reports that an unauthorized hacker has been able to access a computer database and to alter information {{15}} there. The fact that this is not an {{16}} occurrence means that dishonest persons might be able to access bank accounts in electronic payments systems and {{17}} from someone else’s accounts. The {{18}} of this type of fraud is no easy task, and a new field of computer science is developing to {{19}} security issues. A further concern is that the use of electronic means of payment leaves an electronic {{20}} that contains a large amount of personal data. There are concerns that government, employers, and marketers might be able to access these data, thereby violating our privacy.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (29, 2, 2013, 'Text 1', 'In an essay entitled “Making It in America,” the author Adam Davidson relates a joke from cotton country about just how much a modern textile mill has been automated: The average mill has only two employees today, “a man and a dog. The man is there to feed the dog, and the dog is there to keep the man away from the machines.”

Davidson’s article is one of a number of pieces that have recently appeared making the point that the reason we have such stubbornly high unemployment and declining middle-class incomes today is largely because of the big drop in demand because of the Great Recession, but it is also because of the advances in both globalization and the information technology revolution, which are more rapidly than ever replacing labor with machines or foreign workers.

In the past, workers with average skills, doing an average job, could earn an average lifestyle. But, today, average is officially over. Being average just won’t earn you what it used to. It can’t when so many more employers have so much more access to so much more above average cheap foreign labor, cheap robotics, cheap software, cheap automation and cheap genius. Therefore, everyone needs to find their extra – their unique value contribution that makes them stand out in whatever is their field of employment.

Yes, new technology has been eating jobs forever, and always will. But there’s been an acceleration. As Davidson notes, “In the 10 years ending in 2009, [U.S.] factories shed workers so fast that they erased almost all the gains of the previous 70 years; roughly one out of every three manufacturing jobs – about 6 million in total – disappeared.”

There will always be change – new jobs, new products, new services. But the one thing we know for sure is that with each advance in globalization and the I. T. revolution, the best jobs will require workers to have more and better education to make themselves above average.

In a world where average is officially over, there are many things we need to do to support employment, but nothing would be more important than passing some kind of G. I. Bill for the 21st century that ensures that every American has access to post-high school education.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (30, 2, 2013, 'Text 2', 'A century ago, the immigrants from across the Atlantic included settlers and sojourners. Along with the many folks looking to make a permanent home in the United States came those who had no intention to stay, and who would make some money and then go home. Between 1908 and 1915, about 7 million people arrived while about 2 million departed. About a quarter of all Italian immigrants, for example, eventually returned to Italy for good. They even had an affectionate nickname, “uccelli di passaggio,” birds of passage.

Today, we are much more rigid about immigrants. We divide newcomers into two categories: legal or illegal, good or bad. We hail them as Americans in the making, or brand them as aliens to be kicked out. That framework has contributed mightily to our broken immigration system and the long political paralysis over how to fix it. We don’t need more categories, but we need to change the way we think about categories. We need to look beyond strict definitions of legal and illegal. To start, we can recognize the new birds of passage, those living and thriving in the gray areas. We might then begin to solve our immigration challenges.

Crop pickers, violinists, construction workers, entrepreneurs, engineers, home health-care aides and physicists are among today’s birds of passage. They are energetic participants in a global economy driven by the flow of work, money and ideas. They prefer to come and go as opportunity calls them. They can manage to have a job in one place and a family in another.

With or without permission, they straddle laws, jurisdictions and identities with ease. We need them to imagine the United States as a place where they can be productive for a while without committing themselves to staying forever. We need them to feel that home can be both here and there and that they can belong to two nations honorably.

Accommodating this new world of people in motion will require new attitudes on both sides of the immigration battle. Looking beyond the culture war logic of right or wrong means opening up the middle ground and understanding that managing immigration today requires multiple paths and multiple outcomes, including some that are not easy to accomplish legally in the existing system.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (31, 2, 2013, 'Text 3', 'Scientists have found that although we are prone to snap overreactions, if we take a moment and think about how we are likely to react, we can reduce or even eliminate the negative effects of our quick, hard-wired responses.

Snap decisions can be important defense mechanisms; if we are judging whether someone is dangerous, our brains and bodies are hard-wired to react very quickly, within milliseconds. But we need more time to assess other factors. To accurately tell whether someone is sociable, studies show, we need at least a minute, preferably five. It takes a while to judge complex aspects of personality, like neuroticism or open-mindedness.

But snap decisions in reaction to rapid stimuli aren’t exclusive to the interpersonal realm. Psychologists at the University of Toronto found that viewing a fast-food logo for just a few milliseconds primes us to read 20 percent faster, even though reading has little to do with eating. We unconsciously associate fast food with speed and impatience and carry those impulses into whatever else we’re doing, Subjects exposed to fast-food flashes also tend to think a musical piece lasts toolong.

Yet we can reverse such influences. If we know we will overreact to consumer products or housing options when we see a happy face (one reason good sales representatives and real estate agents are always smiling), we can take a moment before buying. If we know female job screeners are more likely to reject attractive female applicants, we can help screeners understand their biases – or hire outside screeners.

John Gottman, the marriage expert, explains that we quickly “thin slice” information reliably only after we ground such snap reactions in “thick sliced” long-term study. When Dr. Gottman really wants to assess whether a couple will stay together, he invites them to his island retreat for a much longer evaluation: two days, not two seconds.

Our ability to mute our hard-wired reactions by pausing is what differentiates us from animals: dogs can think about the future only intermittently or for a few minutes. But historically we have spent about 12 percent of our days contemplating the longer term. Although technology might change the way we react, it hasn’t changed our nature. We still have the imaginative capacity to rise above temptation and reverse the high-speed trend.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (32, 2, 2013, 'Text 4', 'Europe is not a gender-equality heaven. In particular, the corporate workplace will never be completely family-friendly until women are part of senior management decisions, and Europe’s top corporate-governance positions remain overwhelmingly male. Indeed, women hold only 14 per cent of positions on European corporate boards.

The European Union is now considering legislation to compel corporate boards to maintain a certain proportion of women – up to 60 per cent. This proposed mandate was born of frustration. Last year, European Commission Vice President Viviane Reding issued a call to voluntary action. Reding invited corporations to sign up for gender balance goals of 40 per cent female board membership. But her appeal was considered a failure: only 24 companies took it up.

Do we need quotas to ensure that women can continue to climb the corporate ladder fairly as they balance work and family?

“Personally, I don’t like quotas,” Reding said recently. “But I like what the quotas do.” Quotas get action: they “open the way to equality and they break through the glass ceiling,” according to Reding, a result seen in France and other countries with legally binding provisions on placing women in top business positions.

I understand Reding’s reluctance – and her frustration. I don’t like quotas either; they run counter to my belief in meritocracy, governance by the capable. But, when one considers the obstacles to achieving the meritocratic ideal, it does look as if a fairer world must be temporarily ordered.

After all, four decades of evidence has now shown that corporations in Europe as well as the US are evading the meritocratic hiring and promotion of women to top positions – no matter how much “soft pressure” is put upon them. When women do break through to the summit of corporate power – as, for example, Sheryl Sandberg recently did at Facebook – they attract massive attention precisely because they remain the exception to the rule.

If appropriate public policies were in place to help all women – whether CEOs or their children’s caregivers – and all families, Sandberg would be no more newsworthy than any other highly capable person living in a more just society.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (33, 2, 2013, NULL, 'The hugely popular blog the Skint Foodie chronicles how Tony balances his love of good food with living on benefits. After bills, Tony has £ 60 a week to spend, £ 40 of which goes on food, but 10 years ago he was earning £ 130,000 a year working in corporate communications and eating at London’s best restaurants at least twice a week. Then his marriage failed, his career burned out and his drinking became serious. “The community mental health team saved my life. And I felt like that again, to a certain degree, when people responded to the blog so well. It gave me the validation and confidence that I’d lost. But it’s still a day-by-day thing.” Now he’s living in a council flat and fielding offers from literary agents. He’s feeling positive, but he’ll carry on blogging – not about eating as cheaply as you can – “there are so many people in a much worse state, with barely any money to spend on food” – but eating well on a budget. Here’s his advice for economical foodies.

{{41}}

Impulsive spending isn’t an option, so plan your week’s menu in advance, making shopping lists for your ingredients in their exact quantities. I have an Excel template for a week of breakfast, lunch and dinner. Stop laughing: it’s not just cost effective but helps you balance your diet. It’s also a good idea to shop daily instead of weekly, because, being human, you’ll sometimes change your mind about what you fancy.

{{42}}

This is where supermarkets and their anonymity come in handy. With them, there’s not the same embarrassment as when buying one carrot in a little greengrocer. And if you plan properly, you’ll know that you only need, say, 350 g of shin of beef and six rashers of bacon, not whatever weight is pre-packed in the supermarket chiller.

{{43}}

You may proudly claim to only have frozen peas in the freezer – that’s not good enough. Mine is filled with leftovers, bread, stock, meat and fish. Planning ahead should eliminate wastage, but if you have surplus vegetables you’ll do a vegetable soup, and all fruits threatening to “go off” will be cooked or juiced.

{{44}}

Everyone says this, but it really is a top tip for frugal eaters. Shop at butchers, delis and fish-sellers regularly, even for small things, and be super friendly. Soon you’ll feel comfortable asking if they’ve any knuckles of ham for soups and stews, or beef bones, chicken carcasses and fish heads for stock which, more often than not, they’ll let you have for free.

{{45}}

You won’t be eating out a lot, but save your pennies and once every few months treat yourself to a set lunch at a good restaurant – £ 1.75 a week for three months gives you £ 21 – more than enough for a three-course lunch at Michelin-starred Arbutus. It’s £ 16.95 there – or £ 12.99 for a large pizza from Domino’s: I know which I’d rather eat.', 'text', NULL, '{"A": "Live like a peasant", "B": "Balance your diet", "C": "Shopkeepers are your friends", "D": "Remember to treat yourself", "E": "Stick to what you need", "F": "Planning is everything", "G": "Waste not, want not"}'::jsonb, '{"gtype": "heading_matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (34, 3, 2013, NULL, 'I can pick a date from the past 53 years and know instantly where I was, what happened in the news and even the day of the week. I’ve been able to do this since I was four.

I never feel overwhelmed with the amount of information my brain absorbs. My mind seems to be able to cope and the information is stored away neatly. When I think of a sad memory, I do what everybody does – try to put it to one side. I don’t think it’s harder for me just because my memory is clearer. Powerful memory doesn’t make my emotions any more acute or vivid. I can recall the day my grandfather died and the sadness I felt when we went to the hospital the day before. I also remember that the musical play Hair opened on Broadway on the same day – they both just pop into my mind in the same way.', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (35, 4, 2013, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (36, 4, 2013, NULL, NULL, 'text', 'en2/2013-2/2013-2-q48.jpg', NULL, '{"gtype": "writing", "images": ["assets/2013-2-q48.jpg"]}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (37, 1, 2014, NULL, 'Thinner isn’t always better. A number of studies have {{1}} that normal-weight people are in fact at higher risk of some diseases compared to those who are overweight. And there are health conditions for which being overweight is actually {{2}}. For example, heavier women are less likely to develop calcium deficiency than thin women. {{3}}, among the elderly, being somewhat overweight is often an {{4}} of good health.

Of even greater {{5}} is the fact that obesity turns out to be very difficult to define. It is often defined {{6}} body mass index, or BMI. BMI {{7}} body mass divided by the square of height. An adult with a BMI of 18 to 25 is often considered to be normal weight. Between 25 and 30 is overweight. And over 30 is considered obese. Obesity, {{8}}, can be divided into moderately obese, severely obese, and very severely obese.

While such numerical standards seem {{9}}, they are not. Obesity is probably less a matter of weight than body fat. Some people with a high BMI are in fact extremely fit, {{10}} others with a low BMI may be in poor {{11}}. For example, many collegiate and professional football players {{12}} as obese, though their percentage body fat is low. Conversely, someone with a small frame may have high body fat but a {{13}} BMI.

Today we have a(n) {{14}} to label obesity as a disgrace. The overweight are sometimes {{15}} in the media with their faces covered. Stereotypes {{16}} with obesity include laziness, lack of will power, and lower prospects for success. Teachers, employers, and health professionals have been shown to harbor biases against the obese. {{17}} very young children tend to look down on the overweight, and teasing about body build has long been a problem in schools.

Negative attitudes toward obesity, {{18}} in health concerns, have stimulated a number of anti-obesity {{19}}. My own hospital system has banned sugary drinks from its facilities. Many employers have instituted weight loss and fitness initiatives. Michelle Obama has launched a high-visibility campaign {{20}} childhood obesity, even claiming that it represents our greatest national security threat.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (38, 2, 2014, 'Text 1', 'What would you do with $590m? This is now a question for Gloria MacKenzie, an 84-year-old widow who recently emerged from her small, tin-roofed house in Florida to collect the biggest undivided lottery jackpot in history. If she hopes her new-found fortune will yield lasting feelings of fulfilment, she could do worse than read Happy Money by Elizabeth Dunn and Michael Norton.

These two academics use an array of behavioral research to show that the most rewarding ways to spend money can be counterintuitive. Fantasies of great wealth often involve visions of fancy cars and extravagant homes. Yet satisfaction with these material purchases wears off fairly quickly. What was once exciting and new becomes old-hat; regret creeps in. It is far better to spend money on experiences, say Ms Dunn and Mr Norton, like interesting trips, unique meals or even going to the cinema. These purchases often become more valuable with time – as stories or memories – particularly if they involve feeling more connected to others.

This slim volume is packed with tips to help wage slaves as well as lottery winners get the most “happiness bang for your buck.” It seems most people would be better off if they could shorten their commutes to work, spend more time with friends and family and less of it watching television (something the average American spends a whopping two months a year doing, and is hardly jollier for it). Buying gifts or giving to charity is often more pleasurable than purchasing things for oneself, and luxuries are most enjoyable when they are consumed sparingly. This is apparently the reason McDonald’s restricts the availability of its popular McRib – a marketing trick that has turned the pork sandwich into an object of obsession.

Readers of Happy Money are clearly a privileged lot, anxious about fulfilment, not hunger. Money may not quite buy happiness, but people in wealthier countries are generally happier than those in poor ones. Yet the link between feeling good and spending money on others can be seen among rich and poor people around the world, and scarcity enhances the pleasure of most things for most people. Not everyone will agree with the authors’ policy ideas, which range from mandating more holiday time to reducing tax incentives for American homebuyers. But most people will come away from this book believing it was money well spent.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (39, 2, 2014, 'Text 2', 'An article in Scientific American has pointed out that empirical research says that, actually, you think you’re more beautiful than you are. We have a deep-seated need to feel good about ourselves and we naturally employ a number of self-enhancing strategies to achieve this. Social psychologists have amassed oceans of research into what they call the “above average effect”, or “illusory superiority”, and shown that, for example, 70% of us rate ourselves as above average in leadership, 93% in driving and 85% at getting on well with others – all obviously statistical impossibilities.

We rose-tint our memories and put ourselves into self-affirming situations. We become defensive when criticised, and apply negative stereotypes to others to boost our own esteem. We stalk around thinking we’re hot stuff.

Psychologist and behavioural scientist Nicholas Epley oversaw a key study into self-enhancement and attractiveness. Rather than have people simply rate their beauty compared with others, he asked them to identify an original photograph of themselves from a lineup including versions that had been altered to appear more and less attractive. Visual recognition, reads the study, is “an automatic psychological process, occurring rapidly and intuitively with little or no apparent conscious deliberation”. If the subjects quickly chose a falsely flattering image – which most did – they genuinely believed it was really how they looked.

Epley found no significant gender difference in responses. Nor was there any evidence that those who self-enhanced the most (that is, the participants who thought the most positively doctored pictures were real) were doing so to make up for profound insecurities. In fact, those who thought that the images higher up the attractiveness scale were real directly corresponded with those who showed other markers for having higher self-esteem. “I don’t think the findings that we have are any evidence of personal delusion,” says Epley. “It’s a reflection simply of people generally thinking well of themselves.” If you are depressed, you won’t be self-enhancing.

Knowing the results of Epley’s study, it makes sense that many people hate photographs of themselves viscerally – on one level, they don’t even recognise the person in the picture as themselves. Facebook, therefore, is a self-enhancer’s paradise, where people can share only the most flattering photos, the cream of their wit, style, beauty, intellect and lifestyles. It’s not that people’s profiles are dishonest, says Catalina Toma of Wisconsin-Madison University, “but they portray an idealised version of themselves.”', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (40, 2, 2014, 'Text 3', 'The concept of man versus machine is at least as old as the industrial revolution, but this phenomenon tends to be most acutely felt during economic downturns and fragile recoveries. And yet, it would be a mistake to think we are right now simply experiencing the painful side of a boom and bust cycle. Certain jobs have gone away for good, outmoded by machines. Since technology has such an insatiable appetite for eating up human jobs, this phenomenon will continue to restructure our economy in ways we cannot immediately foresee.

When there is rapid improvement in the price and performance of technology, jobs that were once thought to be immune from automation suddenly become threatened. This argument has attracted a lot of attention, via the success of the book Race Against the Machine, by Erik Brynjolfsson and Andrew McAfee, who both hail from MIT’s Center for Digital Business.

This is a powerful argument, and a scary one. And yet, John Hagel, author of The Power of Pull and other books, says Brynjolfsson and McAfee miss the reason why these jobs are so vulnerable to technology in the first place.

Hagel says we have designed jobs in the U.S. that tend to be “tightly scripted” and “highly standardized” ones that leave no room for “individual initiative or creativity”. In short, these are the types of jobs that machines can perform much better at than human beings. That is how we have put a giant target sign on the backs of American workers, Hagel says.

It’s time to reinvent the formula for how work is conducted, since we are still relying on a very 20th century notion of work, Hagel says. In our rapidly changing economy, we more than ever need people in the workplace who can take initiative and exercise their imagination “to respond to unexpected events”. That is not something machines are good at. They are designed to perform very predictable activities.

As Hagel notes, Brynjolfsson and McAfee indeed touched on this point in their book. We need to reframe race against the machine as race with the machine. In other words, we need to look at the ways in which machines can augment human labor rather than replace it. So then the problem is not really about technology, but rather, “how do we innovate our institutions and our work practices?”', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (41, 2, 2014, 'Text 4', 'When the government talks about infrastructure contributing to the economy the focus is usually on roads, railways, broadband and energy. Housing is seldom mentioned.

Why is that? To some extent the housing sector must shoulder the blame. We have not been good at communicating the real value that housing can contribute to economic growth. Then there is the scale of the typical housing project. It is hard - to shove for attention among multibillion pound infrastructure projects, so it is inevitable that the attention is focused elsewhere. But perhaps the most significant reason is that the issue has always been so politically charged.

Nevertheless, the affordable housing situation is desperate. Waiting lists increase all the time and we are simply notbuilding enough new homes.

The comprehensive spending review offers an opportunity for the government to help rectify this. It needs to put historical prejudices to one side and take some steps to address our urgent housing need.

There are some indications that it is preparing to do just that. The communities minister, Don Foster, has hinted that George Osborne, Chancellor of the Exchequer, may introduce more flexibility to the current cap on the amount that local authorities can borrow against their housing stock debt. Evidence shows that 60,000 extra new homes could be built over the next five years if the cap were lifted, increasing GDP by 0.6%.

Ministers should also look at creating greater certainty in the rental environment, which would have a significant impact on the ability of registered providers to fund new developments from revenues.

But it is not just down to the government. While these measures would be welcome in the short term, we must face up to the fact that the existing £ 4.5bn programme of grants to fund new affordable housing, set to expire in 2015, is unlikely to be extended beyond then. The Labour party has recently announced that it will retain a large part of the coalition’s spending plans if it returns to power. The housing sector needs to accept that we are very unlikely to ever return to the era of large-scale public grants. We need to adjust to this changing climate.

While the government’s commitment to long-term funding may have changed, the very pressing need for more affordable housing is real and is not going away.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (42, 2, 2014, NULL, 'Emerging in the late Sixties and reaching a peak in the Seventies, Land Art was one of a range of new forms, including Body Art, Performance Art, Action Art and Installation Art, which pushed art beyond the traditional confines of the studio and gallery. Rather than portraying landscape, land artists used the physical substance of the land itself as their medium.

The British land art, typified by Richard Long’s piece, was not only more domestically scaled, but a lot quirkier than its American counterpart. Indeed, while you might assume that an exhibition of Land Art would consist only of records of works rather than the works themselves, Long’s photograph of his work is the work. Since his “action” is in the past, the photograph is its sole embodiment.

That might seem rather an obscure point, but it sets the tone for an exhibition that contains a lot of black-and-white photographs and relatively few natural objects.

Long is Britain’s best-known Land Artist and his Stone Circle, a perfect ring of purplish rocks from Portishead beach laid out on the gallery floor, represents the elegant, rarefied side of the form. The Boyle Family, on the other hand, stand for its dirty, urban aspect. Comprising artists Mark Boyle and Joan Hills and their children, they recreated random sections of the British landscape on gallery walls. Their Olaf Street Study, a square of brick-strewn waste ground, is one of the few works here to embrace the commonplaceness that characterises most of our experience of the landscape most of the time.

Parks feature, particularly in the earlier works, such as John Hilliard’s very funny Across the Park, in which a long-haired stroller is variously smiled at by a pretty girl and unwittingly assaulted in a sequence of images that turn out to be different parts of the same photograph.

Generally however British land artists preferred to get away from towns, gravitating towards landscapes that are traditionally considered beautiful such as the Lake District or the Wiltshire Downs. While it probably wasn’t apparent at the time, much of this work is permeated by a spirit of romantic escapism that the likes of Wordsworth would have readily understood. Derek Jarman’s yellow-tinted film Towards Avebury, a collection of long, mostly still shots of the Wiltshire landscape, evokes a tradition of English landscape painting stretching from Samuel Palmer to Paul Nash.

In the case of Hamish Fulton, you can’t help feeling that the Scottish artist has simply found a way of making his love of walking pay. A typical work, such as Seven Days, consists of a single beautiful black-and-white photograph taken on an epic walk, with the mileage and number of days taken listed beneath. British Land Art as shown in this well selected, but relatively modestly scaled exhibition wasn’t about imposing on the landscape, more a kind of landscape-orientated light conceptual art created passing through. It had its origins in the great outdoors, but the results were as gallery-bound as the paintings of Turner and Constable.', 'text', NULL, '{"A": "originates from a long walk that the artist took.", "B": "illustrates a kind of landscape-orientated light conceptual art.", "C": "reminds people of the English landscape painting tradition.", "D": "represents the elegance of the British land art.", "E": "depicts the ordinary side of the British land art.", "F": "embodies a romantic escape into the Scottish outdoors.", "G": "contains images from different parts of the same photograph."}'::jsonb, '{"gtype": "matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (43, 3, 2014, NULL, 'Most people would define optimism as being endlessly happy, with a glass that’s perpetually half full. But that’s exactly the kind of false cheerfulness that positive psychologists wouldn’t recommend. “Healthy optimism means being in touch with reality,” says Tal Ben-Shahar, a Harvard professor. According to Ben-Shahar, realistic optimists are those who make the best of things that happen, but not those who believe everything happens for the best.

Ben-Shahar uses three optimistic exercises. When he feels down – say, after giving a bad lecture – he grants himself permission to be human. He reminds himself that not every lecture can be a Nobel winner; some will be less effective than others. Next is reconstruction. He analyzes the weak lecture, learning lessons for the future about what works and what doesn’t. Finally, there is perspective, which involves acknowledging that in the grand scheme of life, one lecture really doesn’t matter.', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (44, 4, 2014, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (45, 4, 2014, NULL, NULL, 'text', 'en2/2014-2/2014-2-q48.jpg', NULL, '{"gtype": "writing", "images": ["assets/2014-2-q48.jpg"]}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (46, 1, 2015, NULL, 'In our contemporary culture, the prospect of communicating with – or even looking at – a stranger is virtually unbearable. Everyone around us seems to agree by the way they cling to their phones, even without a {{1}} on a subway.

It’s a sad reality – our desire to avoid interacting with other human beings – because there’s {{2}} to be gained from talking to the stranger standing by you. But you wouldn’t know it, {{3}} into your phone. This universal protection sends the {{4}} : “Please don’t approach me.”

What is it that makes us feel we need to hide {{5}} our screens?

One answer is fear, according to Jon Wortmann, an executive mental coach. We fear rejection, or that our innocent social advances will be {{6}} as “weird.” We fear we’ll be {{7}} . We fear we’ll be disruptive.

Strangers are inherently {{8}} to us, so we are more likely to feel {{9}} when communicating with them compared with our friends and acquaintances. To avoid this uneasiness, we {{10}} to our phones. “Phones become our security blanket,” Wortmann says. “They are our happy glasses that protect us from what we perceive is going to be more {{11}} .”

But once we rip off the band-aid, tuck our smartphones in our pockets and look up, it doesn’t {{12}} so bad. In one 2011 experiment, behavioral scientists Nicholas Epley and Juliana Schroeder asked commuters to do the unthinkable: Start a {{13}} . They had Chicago train commuters talk to their fellow {{14}} . “When Dr. Epley and Ms. Schroeder asked other people in the same train station to {{15}} how they would feel after talking to a stranger, the commuters thought their {{16}} would be more pleasant if they sat on their own,” The New York Times summarizes. Though the participants didn’t expect a positive experience, after they {{17}} with the experiment, “not a single person reported having been embarrassed.”

{{18}} , these commutes were reportedly more enjoyable compared with those without communication, which makes absolute sense, {{19}} human beings thrive off of social connections. It’s that {{20}} : Talking to strangers can make you feel connected.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (47, 2, 2015, 'Text 1', 'A new study suggests that contrary to most surveys, people are actually more stressed at home than at work. Researchers measured people’s cortisol, which is a stress marker, while they were at work and while they were at home and found it higher at what is supposed to be a place of refuge.

“Further contradicting conventional wisdom, we found that women as well as men have lower levels of stress at work than at home,” writes one of the researchers, Sarah Damaske. In fact women even say they feel better at work, she notes. “It is men, not women, who report being happier at home than at work.” Another surprise is that the findings hold true for both those with children and without, but more so for nonparents. This is why people who work outside the home have better health.

What the study doesn’t measure is whether people are still doing work when they’re at home, whether it is household work or work brought home from the office. For many men, the end of the workday is a time to kick back. For women who stay home, they never get to leave the office. And for women who work outside the home, they often are playing catch-up-with-household tasks. With the blurring of roles, and the fact that the home front lags well behind the workplace in making adjustments for working women, it’s not surprising that women are more stressed at home.

But it’s not just a gender thing. At work, people pretty much know what they’re supposed to be doing: working, making money, doing the tasks they have to do in order to draw an income. The bargain is very pure: Employee puts in hours of physical or mental labor and employee draws out life-sustaining moola.

On the home front, however, people have no such clarity. Rare is the household in which the division of labor is so clinically and methodically laid out. There are a lot of tasks to be done, there are inadequate rewards for most of them. Your home colleagues – your family – have no clear rewards for their labor; they need to be talked into it, or if they’re teenagers, threatened with complete removal of all electronic devices. Plus, they’re your family. You cannot fire your family. You never really get to go home from home.

So it’s not surprising that people are more stressed at home. Not only are the tasks apparently infinite, the co-workers are much harder to motivate.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (48, 2, 2015, 'Text 2', 'For years, studies have found that first-generation college students – those who do not have a parent with a college degree – lag other students on a range of education achievement factors. Their grades are lower and their dropout rates are higher. But since such students are most likely to advance economically if they succeed in higher education, colleges and universities have pushed for decades to recruit more of them. This has created “a paradox” in that recruiting first-generation students, but then watching many of them fail, means that higher education has “continued to reproduce and widen, rather than close” an achievement gap based on social class, according to the depressing beginning of a paper forthcoming in the journal Psychological Science.

But the article is actually quite optimistic, as it outlines a potential solution to this problem, suggesting that an approach (which involves a one-hour, next-to-no-cost program) can close 63 percent of the achievement gap (measured by such factors as grades) between first-generation and other students.

The authors of the paper are from different universities, and their findings are based on a study involving 147 students (who completed the project) at an unnamed private university. First generation was defined as not having a parent with a four-year college degree. Most of the first-generation students (59.1 percent) were recipients of Pell Grants, a federal grant for undergraduates with financial need, while this was true only for 8.6 percent of the students with at least one parent with a four-year degree.

Their thesis – that a relatively modest intervention could have a big impact – was based on the view that first-generation students may be most lacking not in potential but in practical knowledge about how to deal with the issues that face most college students. They cite past research by several authors to show that this is the gap that must be narrowed to close the achievement gap.

Many first-generation students “struggle to navigate the middle-class culture of higher education, learn the ‘rules of the game,’ and take advantage of college resources,” they write. And this becomes more of a problem when colleges don’t talk about the class advantages and disadvantages of different groups of students.

“Because US colleges and universities seldom acknowledge how social class can affect students’ educational experiences, many first-generation students lack insight about why they are struggling and do not understand how students ‘like them’ can improve.”', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (49, 2, 2015, 'Text 3', 'Even in traditional offices, “the lingua franca of corporate America has gotten much more emotional and much more right-brained than it was 20 years ago,” said Harvard Business School professor Nancy Koehn. She started spinning off examples. “If you and I parachuted back to Fortune 500 companies in 1990, we would see much less frequent use of terms like journey, mission, passion. There were goals, there were strategies, there were objectives, but we didn’t talk about energy; we didn’t talk about passion.”

Koehn pointed out that this new era of corporate vocabulary is very “team”-oriented – and not by coincidence. “Let’s not forget sports – in male-dominated corporate America, it’s still a big deal. It’s not explicitly conscious; it’s the idea that I’m a coach, and you’re my team, and we’re in this together. There are lots and lots of CEOs in very different companies, but most think of themselves as coaches and this is their team and they want to win. ”

These terms are also intended to infuse work with meaning – and, as Rakesh Khurana, another professor, points out, increase allegiance to the firm. “You have the importation of terminology that historically used to be associated with non-profit organizations and religious organizations: terms like vision, values, passion, and purpose,” said Khurana.

This new focus on personal fulfillment can help keep employees motivated amid increasingly loud debates over work-life balance. The “mommy wars” of the 1990s are still going on today, prompting arguments about why women still can’t have it all and books like Sheryl Sandberg’s Lean In, whose title has become a buzzword in its own right. Terms like unplug, offline, life-hack, bandwidth, and capacity are all about setting boundaries between the office and the home. But if your work is your “passion,” you’ll be more likely to devote yourself to it, even if that means going home for dinner and then working long after the kids are in bed.

But this seems to be the irony of office speak: Everyone makes fun of it, but managers love it, companies depend on it, and regular people willingly absorb it. As a linguist once said, “You can get people to think it’s nonsense at the same time that you buy into it.” In a workplace that’s fundamentally indifferent to your life and its meaning, office speak can help you figure out how you relate to your work – and how your work defines who you are.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (50, 2, 2015, 'Text 4', 'Many people talked of the 288,000 new jobs the Labor Department reported for June, along with the drop in the unemployment rate to 6.1 percent, as good news. And they were right. For now it appears the economy is creating jobs at a decent pace. We still have a long way to go to get back to full employment, but at least we are now finally moving forward at a faster pace.

However, there is another important part of the jobs picture that was largely overlooked. There was a big jump in the number of people who report voluntarily working part-time. This figure is now 830,000（4.4 percent）above its year ago level.

Before explaining the connection to the Obamacare, it is worth making an important distinction. Many people who work part-time jobs actually want full-time jobs. They take part-time work because this is all they can get. An increase in involuntary part-time work is evidence of weakness in the labor market and it means that many people will be having a very hard time making ends meet.

There was an increase in involuntary part-time in June, but the general direction has been down. Involuntary part-time employment is still far higher than before the recession, but it is down by 640,000 (7.9 percent) from its year ago level.

We know the difference between voluntary and involuntary part-time employment because people tell us. The survey used by the Labor Department asks people if they worked less than 35 hours in the reference week. If the answer is “yes,” they are classified as working part-time. The survey then asks whether they worked less than 35 hours in that week because they wanted to work less than full time or because they had no choice. They are only classified as voluntary part-time workers if they tell the survey taker they chose to work less than 35 hours a week.

The issue of voluntary part-time relates to Obamacare because one of the main purposes was to allow people to get insurance outside of employment. For many people, especially those with serious health conditions or family members with serious health conditions, before Obamacare the only way to get insurance was through a job that provided health insurance.

However, Obamacare has allowed more than 12 million people to either get insurance through Medicaid or the exchanges. These are people who may previously have felt the need to get a full-time job that provided insurance in order to cover themselves and their families. With Obamacare there is no longer a link between employment and insurance.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (51, 2, 2015, NULL, 'Some Old Truths to Help You Overcome Tough Times

Unfortunately, life is not a bed of roses. We are going through life facing sad experiences. Moreover, we are grieving various kinds of loss: a friendship, a romantic relationship or a house. Hard times may hold you down at what usually seems like the most inopportune time, but you should remember that they won’t last forever.

When our time of mourning is over, we press forward, stronger with a greater understanding and respect for life. Furthermore, these losses make us mature and eventually move us toward future opportunities for growth and happiness. I want to share these old truths I’ve learned along the way.

{{41}}

Fear is both useful and harmful. This normal human reaction is used to protect us by signaling danger and preparing us to deal with it. Unfortunately, people create inner barriers with a help of exaggerating fears. My favorite actor Will Smith once said, “Fear is not real. It is a product of thoughts you create. Do not misunderstand me. Danger is very real. But fear is a choice.” I do completely agree that fears are just the product of our luxuriant imagination.

{{42}}

If you are surrounded by problems and cannot stop thinking about the past, try to focus on the present moment. Many of us are weighed down by the past or anxious about the future. You may feel guilt over your past, but you are poisoning the present with the things and circumstances you cannot change. Value the present moment and remember how fortunate you are to be alive. Enjoy the beauty of the world around and keep the eyes open to see the possibilities before you. Happiness is not a point of future and not a moment from the past, but a mindset that can be designed into the present.

{{43}}

Sometimes it is easy to feel bad because you are going through tough times. You can be easily caught up by life problems that you forget to pause and appreciate the things you have. Only strong people prefer to smile and value their life instead of crying and complaining about something.

{{44}}

No matter how isolated you might feel and how serious the situation is, you should always remember that you are not alone. Try to keep in mind that almost everyone respects and wants to help you if you are trying to make a good change in your life, especially your dearest and nearest people. You may have a circle of friends who provide constant good humor, help and companionship. If you have no friends or relatives, try to participate in several online communities, full of people who are always willing to share advice and encouragement.

{{45}}

Today many people find it difficult to trust their own opinion and seek balance by gaining objectivity from external sources. This way you devalue your opinion and show that you are incapable of managing your own life. When you are struggling to achieve something important you should believe in yourself and be sure that your decision is the best. You live in your skin, think your own thoughts, have your own values and make your own choices.', 'text', NULL, '{"A": "You are not alone", "B": "Experience helps you grow", "C": "Pave your own unique path", "D": "Most of your fears are unreal", "E": "Think about the present moment", "F": "Don’t fear responsibility for your life", "G": "There are many things to be grateful for"}'::jsonb, '{"gtype": "heading_matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (52, 3, 2015, NULL, 'Think about driving a route that’s very familiar. It could be your commute to work, a trip into town or the way home. Whichever it is, you know every twist and turn like the back of your hand. On these sorts of trips it’s easy to lose concentration on the driving and pay little attention to the passing scenery. The consequence is that you perceive that the trip has taken less time than it actually has.

This is the well-travelled road effect: People tend to underestimate the time it takes to travel a familiar route.

The effect is caused by the way we allocate our attention. When we travel down a well-known route, because we don’t have to concentrate much, time seems to flow more quickly. And afterwards, when we come to think back on it, we can’t remember the journey well because we didn’t pay much attention to it. So we assume it was shorter.', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (53, 4, 2015, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (54, 4, 2015, NULL, NULL, 'text', 'en2/2015-2/2015-2-q48.jpg', NULL, '{"gtype": "writing", "images": ["assets/2015-2-q48.jpg"]}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (55, 1, 2016, NULL, 'Happy people work differently. They’re more productive, more creative, and willing to take greater risks. And new research suggests that happiness might influence {{1}} firms work, too.

Companies located in places with happier people invest more, according to a recent research paper. {{2}} , firms in happy places spend more on R&D (research and development). That’s because happiness is linked to the kind of longer-term thinking {{3}} for making investments for the future.

The researchers wanted to know if the {{4}} and inclination for risk-taking that come with happiness would {{5}} the way companies invested. So they compared U.S. cities’ average happiness {{6}} by Gallup polling with the investment activity of publicly traded firms in those areas.

{{7}} enough, firms’ investment and R&D intensity were correlated with the happiness of the area in which they were {{8}} . But is it really happiness that’s linked to investment, or could something else about happier cities {{9}} why firms there spend more on R&D? To find out, the researchers controlled for various {{10}} that might make firms more likely to invest – like size, industry, and sales – and for indicators that a place was {{11}} to live in, like growth in wages or population. The link between happiness and investment generally {{12}} even after accounting for these things.

The correlation between happiness and investment was particularly strong for younger firms, which the authors {{13}} to “less codified decision making process” and the possible presence of “younger and less {{14}} managers who are more likely to be influenced by sentiment.” The relationship was {{15}} stronger in places where happiness was spread more {{16}} . Firms seem to invest more in places where most people are relatively happy, rather than in places with happiness inequality.

{{17}} this doesn’t prove that happiness causes firms to invest more or to take a longer-term view, the authors believe it at least {{18}} at that possibility. It’s not hard to imagine that local culture and sentiment would help {{19}} how executives think about the future. “It surely seems plausible that happy people would be more forward-thinking and creative and {{20}} R&D more than the average,” said one researcher.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (56, 2, 2016, 'Text 1', 'It’s true that high-school coding classes aren’t essential for learning computer science in college. Students without experience can catch up after a few introductory courses, said Tom Cortina, the assistant dean at Carnegie Mellon’s School of Computer Science.

However, Cortina said, early exposure is beneficial. When younger kids learn computer science, they learn that it’s not just a confusing, endless string of letters and numbers – but a tool to build apps, or create artwork, or test hypotheses. It’s not as hard for them to transform their thought processes as it is for older students. Breaking down problems into bite-sized chunks and using code to solve them becomes normal. Giving more children this training could increase the number of people interested in the field and help fill the jobs gap, Cortina said.

Students also benefit from learning something about coding before they get to college, where introductory computer-science classes are packed to the brim, which can drive the less-experienced or -determined students away.

The Flatiron School, where people pay to learn programming, started as one of the many coding bootcamps that’s become popular for adults looking for a career change. The high-schoolers get the same curriculum, but “we try to gear lessons toward things they’re interested in,” said Victoria Friedman, an instructor. For instance, one of the apps the students are developing suggests movies based on your mood.

The students in the Flatiron class probably won’t drop out of high school and build the next Facebook. Programming languages have a quick turnover, so the “Ruby on Rails” language they learned may not even be relevant by the time they enter the job market. But the skills they learn – how to think logically through a problem and organize the results – apply to any coding language, said Deborah Seehorn, an education consultant for the state of North Carolina.

Indeed, the Flatiron students might not go into IT at all. But creating a future army of coders is not the sole purpose of the classes. These kids are going to be surrounded by computers – in their pockets, in their offices, in their homes – for the rest of their lives. The younger they learn how computers think, how to coax the machine into producing what they want – the earlier they learn that they have the power to do that – the better.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (57, 2, 2016, 'Text 2', 'Biologists estimate that as many as 2 million lesser prairie chickens – a kind of bird living on stretching grasslands – once lent red to the often grey landscape of the midwestern and southwestern United States. But just some 22,000 birds remain today, occupying about 16% of the species’ historic range.

The crash was a major reason the U.S. Fish and Wildlife Service (USFWS) decided to formally list the bird as threatened. “The lesser prairie chicken is in a desperate situation,” said USFWS Director Daniel Ashe. Some environmentalists, however, were disappointed. They had pushed the agency to designate the bird as “endangered,” a status that gives federal officials greater regulatory power to crack down on threats. But Ashe and others argued that the “threatened” tag gave the federal government flexibility to try out new, potentially less confrontational conservation approaches. In particular, they called for forging closer collaborations with western state governments, which are often uneasy with federal action, and with the private landowners who control an estimated 95% of the prairie chicken’s habitat.

Under the plan, for example, the agency said it would not prosecute landowners or businesses that unintentionally kill, harm, or disturb the bird, as long as they had signed a range-wide management plan to restore prairie chicken habitat. Negotiated by USFWS and the states, the plan requires individuals and businesses that damage habitat as part of their operations to pay into a fund to replace every acre destroyed with 2 new acres of suitable habitat. The fund will also be used to compensate landowners who set aside habitat. USFWS also set an interim goal of restoring prairie chicken populations to an annual average of 67,000 birds over the next 10 years. And it gives the Western Association of Fish and Wildlife Agencies (WAFWA), a coalition of state agencies, the job of monitoring progress. Overall, the idea is to let “states remain in the driver’s seat for managing the species,” Ashe said.

Not everyone buys the win-win rhetoric. Some Congress members are trying to block the plan, and at least a dozen industry groups, four states, and three environmental groups are challenging it in federal court. Not surprisingly, industry groups and states generally argue it goes too far; environmentalists say it doesn’t go far enough. “The federal government is giving responsibility for managing the bird to the same industries that are pushing it to extinction,” says biologist Jay Lininger.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (58, 2, 2016, 'Text 3', 'That everyone’s too busy these days is a cliché. But one specific complaint is made especially mournfully: There’s never any time to read.

What makes the problem thornier is that the usual time-management techniques don’t seem sufficient. The web’s full of articles offering tips on making time to read: “Give up TV” or “Carry a book with you at all times.” But in my experience, using such methods to free up the odd 30 minutes doesn’t work. Sit down to read and the flywheel of work-related thoughts keeps spinning – or else you’re so exhausted that a challenging book’s the last thing you need. The modern mind, Tim Parks, a novelist and critic, writes, “is overwhelmingly inclined toward communication... It is not simply that one is interrupted; it is that one is actually inclined to interruption.” Deep reading requires not just time, but a special kind of time which can’t be obtained merely by becoming more efficient.

In fact, “becoming more efficient” is part of the problem. Thinking of time as a resource to be maximised means you approach it instrumentally, judging any given moment as well spent only in so far as it advances progress toward some goal. Immersive reading, by contrast, depends on being willing to risk inefficiency, goallessness, even time-wasting. Try to slot it in as a to-do list item and you’ll manage only goal-focused reading – useful, sometimes, but not the most fulfilling kind. “The future comes at us like empty bottles along an unstoppable and nearly infinite conveyor belt,” writes Gary Eberle in his book Sacred Time, and “we feel a pressure to fill these different-sized bottles (days, hours, minutes) as they pass, for if they get by without being filled, we will have wasted them.” No mind-set could be worse for losing yourself in a book.

So what does work? Perhaps surprisingly, scheduling regular times for reading. You’d think this might fuel the efficiency mind-set, but in fact, Eberle notes, such ritualistic behaviour helps us “step outside time’s flow” into “soul time.” You could limit distractions by reading only physical books, or on single-purpose e-readers. “Carry a book with you at all times” can actually work, too – providing you dip in often enough, so that reading becomes the default state from which you temporarily surface to take care of business, before dropping back down. On a really good day, it no longer feels as if you’re “making time to read,” but just reading, and making time for everything else.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (59, 2, 2016, 'Text 4', 'Against a backdrop of drastic changes in economy and population structure, younger Americans are drawing a new 21st-century road map to success, a latest poll has found.

Across generational lines, Americans continue to prize many of the same traditional milestones of a successful life, including getting married, having children, owning a home, and retiring in their sixties. But while young and old mostly agree on what constitutes the finish line of a fulfilling life, they offer strikingly different paths for reaching it.

Young people who are still getting started in life were more likely than older adults to prioritize personal fulfillment in their work, to believe they will advance their careers most by regularly changing jobs, to favor communities with more public services and a faster pace of life, to agree that couples should be financially secure before getting married or having children, and to maintain that children are best served by two parents working outside the home, the survey found.

From career to community and family, these contrasts suggest that in the aftermath of the searing Great Recession, those just starting out in life are defining priorities and expectations that will increasingly spread through virtually all aspects of American life, from consumer preferences to housing patterns to politics.

Young and old converge on one key point: Overwhelming majorities of both groups said they believe it is harder for young people today to get started in life than it was for earlier generations. While younger people are somewhat more optimistic than their elders about the prospects for those starting out today, big majorities in both groups believe those “just getting started in life” face a tougher climb than earlier generations in reaching such signpost achievements as securing a good-paying job, starting a family, managing debt, and finding affordable housing.

Pete Schneider considers the climb tougher today. Schneider, a 27-year-old auto technician from the Chicago suburbs, says he struggled to find a job after graduating from college. Even now that he is working steadily, he said, “I can’t afford to pay my monthly mortgage payments on my own, so I have to rent rooms out to people to make that happen.” Looking back, he is struck that his parents could provide a comfortable life for their children even though neither had completed college when he was young. “I still grew up in an upper middle-class home with parents who didn’t have college degrees,” Schneider said. “I don’t think people are capable of that anymore.”', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (60, 2, 2016, NULL, 'Act Your Shoe Size, Not Your Age

As adults, it seems that we are constantly pursuing happiness, often with mixed results. Yet children appear to have it down to an art – and for the most part they don’t need self-help books or therapy. Instead, they look after their wellbeing instinctively, and usually more effectively than we do as grownups. Perhaps it’s time to learn a few lessons from them.

{{41}}

What does a child do when he’s sad? He cries. When he’s angry? He shouts. Scared? Probably a bit of both. As we grow up, we learn to control our emotions so they are manageable and don’t dictate our behaviours, which is in many ways a good thing. But too often we take this process too far and end up suppressing emotions, especially negative ones. That’s about as effective as brushing dirt under a carpet and can even make us ill. What we need to do is find a way to acknowledge and express what we feel appropriately, and then – again, like children – move on.

{{42}}

A couple of Christmases ago, my youngest stepdaughter, who was nine years old at the time, got a Superman T-shirt for Christmas. It cost less than a fiver but she was overjoyed, and couldn’t stop talking about it. Too often we believe that a new job, bigger house or better car will be the magic silver bullet that will allow us to finally be content, but the reality is these things have very little lasting impact on our happiness levels. Instead, being grateful for small things every day is a much better way to improve wellbeing.

{{43}}

Have you ever noticed how much children laugh? If we adults could indulge in a bit of silliness and giggling, we would reduce the stress hormones in our bodies, increase good hormones like endorphins, improve blood flow to our hearts and even have a greater chance of fighting off infection. All of which would, of course, have a positive effect on our happiness levels.

{{44}}

The problem with being a grownup is that there’s an awful lot of serious stuff to deal with – work, mortgage payments, figuring out what to cook for dinner. But as adults we also have the luxury of being able to control our own diaries and it’s important that we schedule in time to enjoy the things we love. Those things might be social, sporting, creative or completely random (dancing around the living room, anyone?) – it doesn’t matter, so long as they’re enjoyable, and not likely to have negative side effects, such as drinking too much alcohol or going on a wild spending spree if you’re on a tight budget.

{{45}}

Having said all of the above, it’s important to add that we shouldn’t try too hard to be happy. Scientists tell us this can backfire and actually have a negative impact on our wellbeing. As the Chinese philosopher Chuang Tzu is reported to have said: “Happiness is the absence of striving for happiness.” And in that, once more, we need to look to the example of our children, to whom happiness is not a goal but a natural byproduct of the way they live.', 'text', NULL, '{"A": "Be silly", "B": "Have fun", "C": "Ask for help", "D": "Express your emotions", "E": "Don’t overthink it", "F": "Be easily pleased", "G": "Notice things"}'::jsonb, '{"gtype": "heading_matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (61, 3, 2016, NULL, 'The supermarket is designed to lure customers into spending as much time as possible within its doors. The reason for this is simple: The longer you stay in the store, the more stuff you’ll see, and the more stuff you see, the more you’ll buy. And supermarkets contain a lot of stuff. The average supermarket, according to the Food Marketing Institute, carries some 44,000 different items, and many carry tens of thousands more. The sheer volume of available choice is enough to send shoppers into a state of information overload. According to brain-scan experiments, the demands of so much decision-making quickly become too much for us. After about 40 minutes of shopping, most people stop struggling to be rationally selective, and instead begin shopping emotionally – which is the point at which we accumulate the 50 percent of stuff in our cart that we never intended buying.', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (62, 4, 2016, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (63, 4, 2016, NULL, NULL, 'text', 'en2/2016-2/2016-2-q48.jpg', NULL, '{"gtype": "writing", "images": ["assets/2016-2-q48.jpg"]}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (64, 1, 2017, NULL, 'People have speculated for centuries about a future without work. Today is no different, with academics, writers, and activists once again {{1}} that technology is replacing human workers. Some imagine that the coming work-free world will be defined by {{2}} : A few wealthy people will own all the capital, and the masses will struggle in an impoverished wasteland.

A different and not mutually exclusive {{3}} holds that the future will be a wasteland of a different sort, one {{4}} by purposelessness: Without jobs to give their lives {{5}} , people will simply become lazy and depressed. {{6}} , today’s unemployed don’t seem to be having a great time. One Gallup poll found that 20 percent of Americans who have been unemployed for at least a year report having depression, double the rate for {{7}} Americans. Also, some research suggests that the {{8}} for rising rates of mortality, mental-health problems, and addiction {{9}} poorly-educated, middle-aged people is a shortage of well-paid jobs. Perhaps this is why many {{10}} the agonizing dullness of a jobless future.

But it doesn’t {{11}} follow from findings like these that a world without work would be filled with unease. Such visions are based on the {{12}} of being unemployed in a society built on the concept of employment. In the {{13}} of work, a society designed with other ends in mind could {{14}} strikingly different circumstances for the future of labor and leisure. Today, the {{15}} of work may be a bit overblown. “Many jobs are boring, degrading, unhealthy, and a waste of human potential,” says John Danaher, a lecturer at the National University of Ireland in Galway.

These days, because leisure time is relatively {{16}} for most workers, people use their free time to counterbalance the intellectual and emotional {{17}} of their jobs. “When I come home from a hard day’s work, I often feel {{18}} ,” Danaher says, adding, “In a world in which I don’t have to work, I might feel rather different” – perhaps different enough to throw himself {{19}} a hobby or a passion project with the intensity usually reserved for {{20}} matters.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (65, 2, 2017, 'Text 1', 'Every Saturday morning, at 9 am, more than 50,000 runners set off to run 5km around their local park. The Parkrun phenomenon began with a dozen friends and has inspired 400 events in the UK and more abroad. Events are free, staffed by thousands of volunteers. Runners range from four years old to grandparents; their times range from Andrew Baddeley’s world record 13 minutes 48 seconds up to an hour.

Parkrun is succeeding where London’s Olympic “legacy” is failing. Ten years ago on Monday, it was announced that the Games of the 30th Olympiad would be in London. Planning documents pledged that the great legacy of the Games would be to lever a nation of sport lovers away from their couches. The population would be fitter, healthier and produce more winners. It has not happened. The number of adults doing weekly sport did rise, by nearly 2 million in the run-up to 2012 – but the general population was growing faster. Worse, the numbers are now falling at an accelerating rate. The opposition claims primary school pupils doing at least two hours of sport a week have nearly halved. Obesity has risen among adults and children. Official retrospections continue as to why London 2012 failed to “inspire a generation.” The success of Parkrun offers answers.

Parkun is not a race but a time trial: Your only competitor is the clock. The ethos welcomes anybody. There is as much joy over a puffed-out first-timer being clapped over the line as there is about top talent shining. The Olympic bidders, by contrast, wanted to get more people doing sport and to produce more elite athletes. The dual aim was mixed up: The stress on success over taking part was intimidating for newcomers.

Indeed, there is something a little absurd in the state getting involved in the planning of such a fundamentally “grassroots” concept as community sports associations. If there is a role for government, it should really be getting involved in providing common goods – making sure there is space for playing fields and the money to pave tennis and netball courts, and encouraging the provision of all these activities in schools. But successive governments have presided over selling green spaces, squeezing money from local authorities and declining attention on sport in education. Instead of wordy, worthy strategies, future governments need to do more to provide the conditions for sport to thrive. Or at least not make them worse.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (66, 2, 2017, 'Text 2', 'With so much focus on children’s use of screens, it’s easy for parents to forget about their own screen use. “Tech is designed to really suck you in,” says Jenny Radesky in her study of digital play, “and digital products are there to promote maximal engagement. It makes it hard to disengage, and leads to a lot of bleed-over into the family routine.”

Radesky has studied the use of mobile phones and tablets at mealtimes by giving mother-child pairs a food-testing exercise. She found that mothers who used devices during the exercise started 20 per cent fewer verbal and 39 per cent fewer nonverbal interactions with their children. During a separate observation, she saw that phones became a source of tension in the family. Parents would be looking at their emails while the children would be making excited bids for their attention.

Infants are wired to look at parents’ faces to try to understand their world, and if those faces are blank and unresponsive – as they often are when absorbed in a device – it can be extremely disconcerting for the children. Radesky cites the “still face experiment” devised by developmental psychologist Ed Tronick in the 1970s. In it, a mother is asked to interact with her child in a normal way before putting on a blank expression and not giving them any visual social feedback: The child becomes increasingly distressed as she tries to capture her mother’s attention. “Parents don’t have to be exquisitely present at all times, but there needs to be a balance and parents need to be responsive and sensitive to a child’s verbal or nonverbal expressions of an emotional need,” says Radesky.

On the other hand, Tronick himself is concerned that the worries about kids’ use of screens are born out of an “oppressive ideology that demands that parents should always be interacting” with their children: “It’s based on a somewhat fantasised, very white, very upper-middle-class ideology that says if you’re failing to expose your child to 30,000 words you are neglecting them.” Tronick believes that just because a child isn’t learning from the screen doesn’t mean there’s no value to it – particularly if it gives parents time to have a shower, do housework or simply have a break from their child. Parents, he says, can get a lot out of using their devices to speak to a friend or get some work out of the way. This can make them feel happier, which lets them be more available to their child the rest of the time.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (67, 2, 2017, 'Text 3', 'Today, widespread social pressure to immediately go to college in conjunction with increasingly high expectations in a fast-moving world often causes students to completely overlook the possibility of taking a gap year. After all, if everyone you know is going to college in the fall, it seems silly to stay back a year, doesn’t it? And after going to school for 12 years, it doesn’t feel natural to spend a year doing something that isn’t academic.

But while this may be true, it’s not a good enough reason to condemn gap years. There’s always a constant fear of falling behind everyone else on the socially perpetuated “race to the finish line,” whether that be toward graduate school, medical school or a lucrative career. But despite common misconceptions, a gap year does not hinder the success of academic pursuits – in fact, it probably enhances it.

Studies from the United States and Australia show that students who take a gap year are generally better prepared for and perform better in college than those who do not. Rather than pulling students back, a gap year pushes them ahead by preparing them for independence, new responsibilities and environmental changes – all things that first-year students often struggle with the most. Gap year experiences can lessen the blow when it comes to adjusting to college and being thrown into a brand new environment, making it easier to focus on academics and activities rather than acclimation blunders.

If you’re not convinced of the inherent value in taking a year off to explore interests, then consider its financial impact on future academic choices. According to the National Center for Education Statistics, nearly 80 percent of college students end up changing their majors at least once. This isn’t surprising, considering the basic mandatory high school curriculum leaves students with a poor understanding of the vast academic possibilities that await them in college. Many students find themselves listing one major on their college applications, but switching to another after taking college classes. It’s not necessarily a bad thing, but depending on the school, it can be costly to make up credits after switching too late in the game. At Boston College, for example, you would have to complete an extra year were you to switch to the nursing school from another department. Taking a gap year to figure things out initially can help prevent stress and save money later on.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (68, 2, 2017, 'Text 4', 'Though often viewed as a problem for western states, the growing frequency of wildfires is a national concern because of its impact on federal tax dollars, says Professor Max Moritz, a specialist in fire ecology and management.

In 2015, the US Forest Service for the first time spent more than half of its $5.5 billion annual budget fighting fires – nearly double the percentage it spent on such efforts 20 years ago. In effect, fewer federal funds today are going towards the agency’s other work – such as forest conservation, watershed and cultural resources management, and infrastructure upkeep – that affect the lives of all Americans.

Another nationwide concern is whether public funds from other agencies are going into construction in fire-prone districts. As Moritz puts it, how often are federal dollars building homes that are likely to be lost to a wildfire?

“It’s already a huge problem from a public expenditure perspective for the whole country,” he says. “We need to take a magnifying glass to that. Like, ‘Wait a minute, is this OK?’ Do we want instead to redirect those funds to concentrate on lower-hazard parts of the landscape?”

Such a view would require a corresponding shift in the way US society today views fire, researchers say.

For one thing, conversations about wildfires need to be more inclusive. Over the past decade, the focus has been on climate change – how the warming of the Earth from greenhouse gases is leading to conditions that worsen fires.

While climate is a key element, Moritz says, it shouldn’t come at the expense of the rest of the equation.

“The human systems and the landscapes we live on are linked, and the interactions go both ways,” he says. Failing to recognize that, he notes, leads to “an overly simplified view of what the solutions might be. Our perception of the problem and of what the solution is becomes very limited.”

At the same time, people continue to treat fire as an event that needs to be wholly controlled and unleashed only out of necessity, says Professor Balch at the University of Colorado. But acknowledging fire’s inevitable presence in human life is an attitude crucial to developing the laws, policies, and practices that make it as safe as possible, she says.

“We’ve disconnected ourselves from living with fire,” Balch says. “It is really important to understand and try and tease out what is the human connection with fire today.”', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (69, 2, 2017, NULL, 'The decline in American manufacturing is a common refrain, particularly from Donald Trump. “We don’t make anything anymore,” he told Fox News, while defending his own made-in-Mexico clothing line.

Without question, manufacturing has taken a significant hit during recent decades, and further trade deals raise questions about whether new shocks could hit manufacturing.

But there is also a different way to look at the data.

Across the country, factory owners are now grappling with a new challenge: Instead of having too many workers, they may end up with too few. Despite trade competition and outsourcing, American manufacturing still needs to replace tens of thousands of retiring boomers every year. Millennials may not be that interested in taking their place. Other industries are recruiting them with similar or better pay.

For factory owners, it all adds up to stiff competition for workers – and upward pressure on wages. “They’re harder to find and they have job offers,” says Jay Dunwell, president of Wolverine Coil Spring, a family-owned firm, “They may be coming [into the workforce], but they’ve been plucked by other industries that are also doing as well as manufacturing.” Mr. Dunwell has begun bringing high school juniors to the factory so they can get exposed to its culture.

At RoMan Manufacturing, a maker of electrical transformers and welding equipment that his father cofounded in 1980, Robert Roth keeps a close eye on the age of his nearly 200 workers. Five are retiring this year. Mr. Roth has three community-college students enrolled in a work-placement program, with a starting wage of $13 an hour that rises to $17 after two years.

At a worktable inside the transformer plant, young Jason Stenquist looks flustered by the copper coils he’s trying to assemble and the arrival of two visitors. It’s his first week on the job. Asked about his choice of career, he says at high school he considered medical school before switching to electrical engineering. “I love working with tools. I love creating,” he says.

But to win over these young workers, manufacturers have to clear another major hurdle: parents, who lived through the worst US economic downturn since the Great Depression, telling them to avoid the factory. Millennials “remember their father and mother both were laid off. They blame it on the manufacturing recession,” says Birgit Klohs, chief executive of The Right Place, a business development agency for western Michigan.

These concerns aren’t misplaced: Employment in manufacturing has fallen from 17 million in 1970 to 12 million in 2015. When the recovery began, worker shortages first appeared in the high-skilled trades. Now shortages are appearing at the mid-skill levels.

“The gap is between the jobs that take no skills and those that require a lot of skill,” says Rob Spohr, a business professor at Montcalm Community College. “There’re enough people to fill the jobs at McDonalds and other places where you don’t need to have much skill. It’s that gap in between, and that’s where the problem is.”

Julie Parks of Grand Rapids Community College points to another key to luring Millennials into manufacturing: a work/life balance. While their parents were content to work long hours, young people value flexibility. “Overtime is not attractive to this generation. They really want to live their lives,” she says.', 'text', NULL, '{"A": "says that he switched to electrical engineering because he loves working with tools.", "B": "points out that there are enough people to fill the jobs that don’t need much skill.", "C": "points out that the US doesn’t manufacture anything anymore.", "D": "believes that it is important to keep a close eye on the age of his workers.", "E": "says that for factory owners, workers are harder to find because of stiff competition.", "F": "points out that a work/life balance can attract young people into manufacturing.", "G": "says that the manufacturing recession is to blame for the lay-off of the young people’s parents."}'::jsonb, '{"gtype": "matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (70, 3, 2017, NULL, 'My dream has always been to work somewhere in an area between fashion and publishing. Two years before graduating from secondary school, I took a sewing and design course thinking that I would move on to a fashion design course. However, during that course I realized I was not good enough in this area to compete with other creative personalities in the future, so I decided that it was not the right path for me. Before applying for university I told everyone that I would study journalism, because writing was, and still is, one of my favourite activities. But, to be honest, I said it, because I thought that fashion and me together was just a dream – I knew that no one could imagine me in the fashion industry at all! So I decided to look for some fashion-related courses that included writing. This is when I noticed the course “Fashion Media & Promotion.”', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (71, 4, 2017, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (72, 4, 2017, NULL, NULL, 'text', 'en2/2017-2/2017-2-q48.jpg', NULL, '{"gtype": "writing", "images": ["assets/2017-2-q48.jpg"]}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (73, 1, 2018, NULL, 'Why do people read negative Internet comments and do other things that will obviously be painful? Because humans have an inherent need to {{1}} uncertainty, according to a recent study in Psychological Science. The new research reveals that the need to know is so strong that people will {{2}} to satisfy their curiosity even when it is clear the answer will {{3}} .

In a series of four experiments, behavioral scientists at the University of Chicago and the Wisconsin School of Business tested students’ willingness to {{4}} themselves to unpleasant stimuli in an effort to satisfy curiosity. For one {{5}} , each participant was shown a pile of pens that the researcher claimed were from a previous experiment. The twist? Half of the pens would {{6}} an electric shock when clicked.

Twenty-seven students were told which pens were electrified; another twenty-seven were told only that some were electrified. {{7}} left alone in the room, the students who did not know which ones would shock them clicked more pens and incurred more shocks than the students who knew what would {{8}} . Subsequent experiments reproduced this effect with other stimuli, {{9}} the sound of fingernails on a chalkboard and photographs of disgusting insects.

The drive to {{10}} is deeply rooted in humans, much the same as the basic drives for {{11}} or shelter, says Christopher Hsee of the University of Chicago. Curiosity is often considered a good instinct – it can {{12}} new scientific advances, for instance – but sometimes such {{13}} can backfire. The insight that curiosity can drive you to do {{14}} things is a profound one.

Unhealthy curiosity is possible to {{15}} , however. In a final experiment, participants who were encouraged to {{16}} how they would feel after viewing an unpleasant picture were less likely to {{17}} to see such an image. These results suggest that imagining the {{18}} of following through on one’s curiosity ahead of time can help determine {{19}} it is worth the endeavor. “Thinking about long-term {{20}} is key to reducing the possible negative effects of curiosity,” Hsee says. In other words, don’t read online comments.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (74, 2, 2018, 'Text 1', 'It is curious that Stephen Koziatek feels almost as though he has to justify his efforts to give his students a better future.

Mr. Koziatek is part of something pioneering. He is a teacher at a New Hampshire high school where learning is not something of books and tests and mechanical memorization, but practical. When did it become accepted wisdom that students should be able to name the 13th president of the United States but be utterly overwhelmed by a broken bike chain?

As Koziatek knows, there is learning in just about everything. Nothing is necessarily gained by forcing students to learn geometry at a graffitied desk stuck with generations of discarded chewing gum. They can also learn geometry by assembling a bicycle.

But he’s also found a kind of insidious prejudice. Working with your hands is seen as almost a mark of inferiority. Schools in the family of vocational education “have that stereotype...that it’s for kids who can’t make it academically,” he says.

On one hand, that viewpoint is a logical product of America’s evolution. Manufacturing is not the economic engine that it once was. The job security that the US economy once offered to high school graduates has largely evaporated. More education is the new principle. We want more for our kids, and rightfully so.

But the headlong push into bachelor’s degrees for all – and the subtle devaluing of anything less – misses an important point: That’s not the only thing the American economy needs. Yes, a bachelor’s degree opens more doors. But even now, 54 percent of the jobs in the country are middle-skill jobs, such as construction and high-skill manufacturing. But only 44 percent of workers are adequately trained.

In other words, at a time when the working class has turned the country on its political head, frustrated that the opportunity that once defined America is vanishing, one obvious solution is staring us in the face. There is a gap in working-class jobs, but the workers who need those jobs most aren’t equipped to do them. Koziatek’s Manchester School of Technology High School is trying to fill that gap.

Koziatek’s school is a wake-up call. When education becomes one-size-fits-all, it risks overlooking a nation’s diversity of gifts.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (75, 2, 2018, 'Text 2', 'While fossil fuels – coal, oil, gas – still generate roughly 85 percent of the world’s energy supply, it’s clearer than ever that the future belongs to renewable sources such as wind and solar. The move to renewables is picking up momentum around the world: They now account for more than half of new power sources going on line.

Some growth stems from a commitment by governments and farsighted businesses to fund cleaner energy sources. But increasingly the story is about the plummeting prices of renewables, especially wind and solar. The cost of solar panels has dropped by 80 percent and the cost of wind turbines by close to one-third in the past eight years.

In many parts of the world renewable energy is already a principal energy source. In Scotland, for example, wind turbines provide enough electricity to power 95 percent of homes. While the rest of the world takes the lead, notably China and Europe, the United States is also seeing a remarkable shift. In March, for the first time, wind and solar power accounted for more than 10 percent of the power generated in the US, reported the US Energy Information Administration.

President Trump has underlined fossil fuels – especially coal – as the path to economic growth. In a recent speech in Iowa, he dismissed wind power as an unreliable energy source. But that message did not play well with many in Iowa, where wind turbines dot the fields and provide 36 percent of the state’s electricity generation – and where tech giants like Microsoft are being attracted by the availability of clean energy to power their data centers.

The question “what happens when the wind doesn’t blow or the sun doesn’t shine?” has provided a quick put-down for skeptics. But a boost in the storage capacity of batteries is making their ability to keep power flowing around the clock more likely.

The advance is driven in part by vehicle manufacturers, who are placing big bets on battery-powered electric vehicles. Although electric cars are still a rarity on roads now, this massive investment could change the picture rapidly in coming years.

While there’s a long way to go, the trend lines for renewables are spiking. The pace of change in energy sources appears to be speeding up – perhaps just in time to have a meaningful effect in slowing climate change. What Washington does – or doesn’t do – to promote alternative energy may mean less and less at a time of a global shift in thought.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (76, 2, 2018, 'Text 3', 'The power and ambition of the giants of the digital economy is astonishing- Amazon has just announced the purchase of the upmarket grocery chain Whole Foods for ＄ 13.5bn, but two years ago Facebook paid even more than that to acquire the WhatsApp messaging service, which doesn’t have any physical product at all. What WhatsApp offered Facebook was an intricate and finely detailed web of its users’ friendships and social lives.

Facebook promised the European commission then that it would not link phone numbers to Facebook identities, but it broke the promise almost as soon as the deal went through. Even without knowing what was in the messages, the knowledge of who sent them and to whom was enormously revealing and still could be. What political journalist, what party whip, would not want to know the makeup of the WhatsApp groups in which Theresa May’s enemies are currently plotting? It may be that the value of Whole Foods to Amazon is not so much the 460 shops it owns, but the records of which customers have purchased what.

Competition law appears to be the only way to address these imbalances of power. But it is clumsy. For one thing, it is very slow compared to the pace of change within the digital economy. By the time a problem has been addressed and remedied it may have vanished in the marketplace, to be replaced by new abuses of power. But there is a deeper conceptual problem, too. Competition law as presently interpreted deals with financial disadvantage to consumers and this is not obvious when the users of these services don’t pay for them. The users of their services are not their customers. That would be the people who buy advertising from them – and Facebook and Google, the two virtual giants, dominate digital advertising to the disadvantage of all other media and entertainment companies.

The product they’re selling is data, and we, the users, convert our lives to data for the benefit of the digital giants. Just as some ants farm the bugs called aphids for the honeydew they produce when they feed, so Google farms us for the data that our digital lives yield. Ants keep predatory insects away from where their aphids feed; Gmail keeps the spammers out of our inboxes. It doesn’t feel like a human or democratic relationship, even if both sides benefit.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (77, 2, 2018, 'Text 4', 'To combat the trap of putting a premium on being busy, Cal Newport, author of Deep Work: Rules for Focused Success in a Distracted World, recommends building a habit of “deep work” – the ability to focus without distraction.

There are a number of approaches to mastering the art of deep work – be it lengthy retreats dedicated to a specific task; developing a daily ritual; or taking a “journalistic” approach to seizing moments of deep work when you can throughout the day. Whichever approach, the key is to determine your length of focus time and stick to it.

Newport also recommends “deep scheduling” to combat constant interruptions and get more done in less time. “At any given point, I should have deep work scheduled for roughly the next month. Once on the calendar, I protect this time like I would a doctor’s appointment or important meeting”, he writes.

Another approach to getting more done in less time is to rethink how you prioritise your day – in particular how we craft our to-do lists. Tim Harford, author of Messy: The Power of Disorder to Transform Our Lives, points to a study in the early 1980s that divided undergraduates into two groups: some were advised to set out monthly goals and study activities; others were told to plan activities and goals in much more detail, day by day.

While the researchers assumed that the well-structured daily plans would be most effective when it came to the execution of tasks, they were wrong: the detailed daily plans demotivated students. Harford argues that inevitable distractions often render the daily to-do list ineffective, while leaving room for improvisation in such a list can reap the best results.

In order to make the most of our focus and energy, we also need to embrace downtime, or as Newport suggests, “be lazy”.

“Idleness is not just a vacation, an indulgence or a vice; it is as indispensable to the brain as vitamin D is to the body…[idleness] is, paradoxically, necessary to getting any work done,” he argues.

Srini Pillay, an assistant professor of psychiatry at Harvard Medical School, believes this counterintuitive link between downtime and productivity may be due to the way our brains operate. When our brains switch between being focused and unfocused on a task, they tend to be more efficient.

“What people don’t realise is that in order to complete these tasks they need to use both the focus and unfocus circuits in their brain,” says Pillay.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (78, 2, 2018, NULL, 'Five ways to make conversation with anyone

Conversations are links, which means when you have a conversation with a new person a link gets formed and every conversation you have after that moment will strengthen the link.

You meet new people every day: the grocery worker, the cab driver, new people at work or the security guard at the door. Simply starting a conversation with them will form a link.

Here are five simple ways that you can make the first move and start a conversation with strangers.

{{41}}

Suppose you are in a room with someone you don’t know and something within you says “I want to talk with this person” – this is something that mostly happens with all of us. You wanted to say something – the first word – but it just won’t come out, it feels like it is stuck somewhere. I know the feeling and here is my advice: just get it out.

Just think: what is the worst that could happen? They won’t talk with you? Well, they are not talking with you now!

I truly believe that once you get that first word out everything else will just flow.

So keep it simple: “Hi”, “Hey”or “Hello” – do the best you can to gather all of the enthusiasm and energy you can, put on a big smile and say “Hi”.

{{42}}

It is a problem all of us face; you have limited time with the person that you want to talk with and you want to make this talk memorable.

Honestly, if we got stuck in the rut of “hi”, “hello”, “how are you?” and “what is going on?”, you will fail to give the initial jolt to the conversation that can make it so memorable.

So don’t be afraid to ask more personal questions. Trust me, you’ll be surprised to see how much people are willing to share if you just ask.

{{43}}

When you meet a person for the first time, make an effort to find the things which you and that person have in common so that you can build the conversation from that point. When you start conversation from there and then move outwards, you’ll find all of a sudden that the conversation becomes a lot easier.

{{44}}

Imagine you are pouring your heart out to someone and they are just busy on their phone, and if you ask for their attention you get the response “I canmultitask”.

So when someone tries to communicate with you, just be in that communication wholeheartedly. Make eye contact. Trust me, eye contact is where all the magic happens. When you make eye contact, you can feel the conversation.

{{45}}

You all came into a conversation where you first met the person, but after some time you may have met again and have forgotten their name. Isn’t that awkward! So, remember the little details of the people you met or you talked with; perhaps the places they have been to, the places they want to go, the things they like, the things they hate – whatever you talk about.

When you remember such things you can automatically become investor in their wellbeing. So they feel a responsibility to you to keep that relationship going.

That’s it. Five amazing ways that you can make conversation with almost anyone. Every person is a really good book to read, or to have a conversation with!', 'text', NULL, '{"A": "Just say it", "B": "Be present", "C": "Pay a unique compliment", "D": "Name, places, things", "E": "Find the “me too”s", "F": "Skip the small talk", "G": "Ask for an opinion"}'::jsonb, '{"gtype": "heading_matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (79, 3, 2018, NULL, 'A fifth grader gets a homework assignment to select his future career path from a list of occupations. He ticks “astronaut” but quickly adds “scientist” to the list and selects it as well. The boy is convinced that if he reads enough, he can explore as many career paths as he likes. And so he reads – everything from encyclopedias to science fiction novels. He reads so passionately that his parents have to institute a “no reading policy” at the dinner table.

That boy was Bill Gates, and he hasn’t stopped reading yet – not even after becoming one of the most successful people on the planet. Nowadays, his reading material has changed from science fiction and reference books: recently, he revealed that he reads at least 50 nonfiction books a year. Gates chooses nonfiction titles because they explain how the world works. “Each book opens up new avenues of knowledge to explore”, Gates says.', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (80, 4, 2018, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (81, 4, 2018, NULL, NULL, 'text', 'en2/2018-2/2018-2-q48.jpg', NULL, '{"gtype": "writing", "images": ["assets/2018-2-q48.jpg"]}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (82, 1, 2019, NULL, 'Weighing yourself regularly is a wonderful way to stay aware of any significant weight fluctuations. {{1}} , when done too often, this habit can sometimes hurt more than it {{2}} .

As for me, weighing myself every day caused me to shift my focus from being generally healthy and physically active, to focusing {{3}} on the scale. That was bad to my overall fitness goals. I had gained weight in the form of muscle mass, but thinking only of {{4}} the number on the scale, I altered my training program. That conflicted with how I needed to train to {{5}} my goals.

I also found that weighing myself daily did not provide an accurate {{6}} of the hard work and progress I was making in the gym. It takes about three weeks to a month to notice significant changes in your weight {{7}} altering your training program. The most {{8}} changes will be observed in skill level, strength and inches lost.

For these {{9}} , I stopped weighing myself every day and switched to a bimonthly weighing schedule {{10}} . Since weight loss is not my goal, it is less important for me to {{11}} my weight each week. Weighing every other week allows me to observe and {{12}} any significant weight changes. That tells me whether I need to {{13}} my training program.

I use my bimonthly weigh-in {{14}} to get information about my nutrition as well. If my training intensity remains the same, but I’m constantly {{15}} and dropping weight, this is a {{16}} that I need to increase my daily caloricintake.

The {{17}} to stop weighing myself every day has done wonders for my overall health, fitness and well-being. I’m experiencing increased zeal for working out since I no longer carry the burden of a {{18}} morning weigh-in. I’ve also experienced greater success in achieving my specific fitness goals, {{19}} I’m training according to those goals, not the numbers on a scale.

Rather than {{20}} over the scale, turn your focus to how you look, feel, how your clothes fit and your overall energy level.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (83, 2, 2019, 'Text 1', 'Unlike so-called basic emotions such as sadness, fear, and anger, guilt emerges a little later, in conjunction with a child’s growing grasp of social and moral norms. Children aren’t born knowing how to say “I’m sorry”; rather, they learn over time that such statements appease parents and friends – and their own consciences. This is why researchers generally regardso-called moral guilt, in the right amount, to be a good thing.

In the popular imagination, of course, guilt still gets a bad rap. It is deeply uncomfortable – it’s the emotional equivalent of wearing a jacket weighted with stones. Yet this understanding is outdated. “There has been a kind of revival or a rethinking about what guilt is and what role guilt can serve,” says Amrisha Vaish, a psychology researcher at the University of Virginia, adding that this revival is part of a larger recognition that emotions aren’t binary – feelings that may be advantageous in one context may be harmful in another. Jealousy and anger, for example, may have evolved to alert us to important inequalities. Too much happiness can be destructive.

And guilt, by prompting us to think more deeply about our goodness, can encourage humans to make up for errors and fix relationships. Guilt, in other words, can help hold a cooperative species together. It is a kind of social glue.

Viewed in this light, guilt is an opportunity. Work by Tina Malti, a psychology professor at the University of Toronto, suggests that guilt may compensate for an emotional deficiency. In a number of studies, Malti and others have shown that guilt and sympathy may represent different pathways to cooperation and sharing. Some kids who are low in sympathy may make up for that shortfall by experiencing more guilt, which can rein in their nastier impulses. And vice versa: High sympathy can substitute for low guilt.

In a 2014 study, for example, Malti looked at 244 children. Using caregiver assessments and the children’s self-observations, she rated each child’s overall sympathy level and his or her tendency to feel negative emotions after moral transgressions. Then the kids were handed chocolate coins, and given a chance to share them with an anonymous child. For the low-sympathy kids, how much they shared appeared to turn on how inclined they were to feel guilty. The guilt-prone ones shared more, even though they hadn’t magically become more sympathetic to the other child’s deprivation.

“That’s good news, ” Malti says. “We can be prosocial because we caused harm and we feel regret.”', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (84, 2, 2019, 'Text 2', 'Forests give us shade, quiet and one of the harder challenges in the fight against climate change. Even as we humans count on forests to soak up a good share of the carbon dioxide we produce, we are threatening their ability to do so. The climate change we are hastening could one day leave us with forests that emit more carbon than they absorb.

Thankfully, there is a way out of this trap – but it involves striking a subtle balance. Helping forests flourish as valuable “carbon sinks” long into the future may require reducing their capacity to absorb carbon now. California is leading the way, as it does on so many climate efforts, in figuring out the details.

The state’s proposed Forest Carbon Plan aims to double efforts to thin out young trees and clear brush in parts of the forest. This temporarily lowers carbon-carrying capacity. But the remaining trees draw a greater share of the available moisture, so they grow and thrive, restoring the forest’s capacity to pull carbon from the air. Healthy trees are also better able to fend off insects. The landscape is rendered less easily burnable. Even in the event of a fire, fewer trees are consumed.

The need for such planning is increasingly urgent. Already, since 2010, drought and insects have killed over 100 million trees in California, most of them in 2016 alone, and wildfires have burned hundreds of thousands of acres.

California plans to treat 35, 000 acres of forest a year by 2020, and 60,000 by 2030 – financed from the proceeds of the state’s emissions-permit auctions. That’s only a small share of the total acreage that could benefit, about half a million acres in all, so it will be vital to prioritize areas at greatest risk of fire or drought.

The strategy also aims to ensure that carbon in woody material removed from the forests is locked away in the form of solid lumber or burned as biofuel in vehicles that would otherwise run on fossil fuels. New research on transportation biofuels is already under way.

State governments are well accustomed to managing forests, but traditionally they’ve focused on wildlife, watersheds and opportunities for recreation. Only recently have they come to see the vital part forests will have to play in storing carbon. California’s plan, which is expected to be finalized by the governor next year, should serve as a model.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (85, 2, 2019, 'Text 3', 'American farmers have been complaining of labor shortages for several years. The complaints are unlikely to stop without an overhaul of immigration rules for farm workers.

Congress has obstructed efforts to create a more straightforward visa for agricultural workers that would let foreign workers stay longer in the U.S. and change jobs within the industry. If this doesn’t change, American businesses, communities, and consumers will be the losers.

Perhaps half of U.S. farm laborers are undocumented immigrants. As fewer such workers enter the country, the characteristics of the agricultural workforce are changing. Today’s farm laborers, while still predominantly born in Mexico, are more likely to be settled rather than migrating and more likely to be married than single. They’re also aging. At the start of this century, about one-third of crop workers were over the age of 35. Now more than half are. And picking crops is hard on older bodies. One oft-debated cure for this labor shortage remains as implausible as it’s been all along: Native U.S. workers won’t be returning to the farm.

Mechanization isn’t the answer, either – not yet, at least. Production of corn, cotton, rice, soybeans, and wheat has been largely mechanized, but many high-value, labor-intensive crops, such as strawberries, need labor. Even dairy farms, where robots do a small share of milking, have a long way to go before they’re automated.

As a result, farms have grown increasingly reliant on temporary guest workers using the H-2A visa to fill the gaps in the workforce. Starting around 2012, requests for the visas rose sharply; from 2011 to 2016 the number of visas issued more than doubled.

The H-2A visa has no numerical cap, unlike the H-2B visa for nonagricultural work, which is limited to 66,000 a year. Even so, employers complain they aren’t given all the workers they need. The process is cumbersome, expensive, and unreliable. One survey found that bureaucratic delays led the average H-2A worker to arrive on the job 22 days late. The shortage is compounded by federal immigration raids, which remove some workers and drive others underground.

In a 2012 survey, 71 percent of tree-fruit growers and almost 80 percent of raisin and berry growers said they were short of labor. Some western farmers have responded by moving operations to Mexico. From 1998 to 2000, 14.5 percent of the fruit Americans consumed was imported. Little more than a decade later, the share of imports was 25.8 percent.

In effect, the U.S. can import food or it can import the workers who pick it.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (86, 2, 2019, 'Text 4', 'Arnold Schwarzenegger, Dia Mirza and Adrian Grenier have a message for you: It’s easy to beat plastic. They’re part of a bunch of celebrities starring in a new video for World Environment Day – encouraging you, the consumer, to swap out your single-use plastic staples like straws and cutlery to combat the plastics crisis.

The key messages that have been put together for World Environment Day do include a call for governments to enact legislation to curb single-use plastics. But the overarching message is directed at individuals.

My concern with leaving it up to the individual, however, is our limited sense of what needs to be achieved. On their own, taking our own bags to the grocery store or quitting plastic straws, for example, will accomplish little and require very little of us. They could even be detrimental, satisfying a need to have “done our bit” without ever progressing onto bigger, bolder, more effective actions – a kind of “moral licensing” that allays our concerns and stops us doing more and asking more of those in charge.

While the conversation around our environment and our responsibility toward it remains centered on shopping bags and straws, we’re ignoring the balance of power that implies that as “consumers” we must shop sustainably, rather than as “citizens” hold our governments and industries to account to push for real systemic change.

It’s important to acknowledge that the environment isn’t everyone’s priority – or even most people’s. We shouldn’t expect it to be. In her latest book, Why Good People Do Bad Environmental Things, Wellesley College professor Elizabeth R. DeSombre argues that the best way to collectively change the behavior of large numbers of people is for the change to be structural.

This might mean implementing policy such as a plastic tax that adds a cost to environmentally problematic action, or banning single-use plastics altogether. India has just announced it will “eliminate all single-use plastic in the country by 2022.” There are also incentive-based ways of making better environmental choices easier, such as ensuring recycling is at least as easy as trash disposal.

DeSombre isn’t saying people should stop caring about the environment. It’s just that individual actions are too slow, she says, for that to be the only, or even primary, approach to changing widespread behavior.

None of this is about writing off the individual. It’s just about putting things into perspective. We don’t have time to wait. We need progressive policies that shape collective action (and rein in polluting businesses), alongside engaged citizens pushing for change.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (87, 2, 2019, NULL, 'In choosing a new home, Camille McClain’s kids have a single demand: a backyard.

McClain’s little ones aren’t the only kids who have an opinion when it comes to housing, and in many cases youngsters’ views weigh heavily on parents’ real estate decisions, according to a 2018 Harris Poll survey of more than 2,000 U.S. adults.

While more families buck an older-generation proclivity to leave kids in the dark about real estate decisions, realty agents and psychologists have mixed views about the financial, personal and long-term effects kids’ opinions mayhave.

The idea of involving children in a big decision is a great idea because it can help them feel a sense of control and ownership in what can be an overwhelming process, said Ryan Hooper, clinical psychologist in Chicago.

“Children may face serious difficulties in coping with significant moves, especially if it removes them from their current school or support system,” he said.

Greg Jaroszewski, real estate broker with Gagliardo Realty Associates, said he’s not convinced that kids should be involved in selecting a home – but their opinions should be considered in regards to proximity to friends and social activities, if possible.

Younger children should feel like they’re choosing their home – without actually getting a choice in the matter, said Adam Bailey, real estate attorney based in New York.

Asking them questions about what they like about the backyard of a potential home will make them feel like they’re being included in the decision-making process, Bailey said.

Many of the aspects of homebuying aren’t a consideration for children, said Tracey Hampson, a real estate agent based in Santa Clarita, Calif. And placing too much emphasis on their opinions can ruin a fantastic home purchase.

“Speaking with your children before you make a real estate decision is wise, but I wouldn’t base the purchasing decision solely on their opinions.” Hampsonsaid.

The other issue is that many children – especially older ones – may base their real state knowledge on HGTV shows, said Aaron Norris of The Norris Group in Riverside, Calif.

“They love Chip and Joanna Gaines just as much as the rest of us,” he said. “HGTV has seriously changed how people view real estate. It’s not shelter, it’s a lifestyle. With that mindset change come some serious money consequences.”

Kids tend to get stuck in the features and the immediate benefits to them personally, Norris said.

Parents need to remind their children that their needs and desires may change over time, said Julie Gurner, a real estate analyst with FitSmallBusiness.com.

“Their opinions can change tomorrow,” Gurner said. “Harsh as it may be to say, that decision should likely not be made contingent on a child’s opinions, but rather made for them with great consideration into what home can meet their needs best–and give them an opportunity to customize it a bit and make it their own.”

This advice is more relevant now than ever before, even as more parents want to embrace the ideas of their children, despite the current housing crunch.', 'text', NULL, '{"A": "remarks that significant moves may pose challenges to children.", "B": "says that it is wise to leave kids in the dark about real estate decisions.", "C": "advises that home purchases should not be based only on children’s opinions.", "D": "thinks that children should be given a sense of involvement in homebuying decisions.", "E": "notes that aspects like children’s friends and social activities should be considered upon homebuying.", "F": "believes that homebuying decisions should be based on children’s needs rather than their opinions.", "G": "assumes that many children’s views on real estate are influenced by the media."}'::jsonb, '{"gtype": "matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (88, 3, 2019, NULL, 'It is easy to underestimate English writer James Herriot. He had such a pleasant, readable style that one might think that anyone could imitate it. How many times have I heard people say, “I could write a book. I just haven’t the time.” Easily said. Not so easily done. James Herriot, contrary to popular opinion, did not find it easy in his early days of, as he put it, “having a go at the writing game”. While he obviously had an abundance of natural talent, the final, polished work that he gave to the world was the result of years of practicing, re-writing and reading. Like the majority of authors, he had to suffer many disappointments and rejections along the way, but these made him all the more determined to succeed. Everything he achieved in life was earned the hard way and his success in the literary field was no exception.', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (89, 4, 2019, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (90, 4, 2019, NULL, NULL, 'text', 'en2/2019-2/2019-2-q48.jpg', NULL, '{"gtype": "writing", "images": ["assets/2019-2-q48.jpg"]}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (91, 1, 2020, NULL, 'Being a good parent is what every parent would like to be. But defining what it means to be a good parent is undoubtedly very {{1}} , particularly since children respond differently to the same style of parenting. A calm, rule-following child might respond better to a different sort of parenting than, {{2}} , a younger sibling.

{{3}} , there’s another sort of parent that’s a bit easier to {{4}} : a patient parent. Children of every age benefit from patient parenting. Still, {{5}} every parent would like to be patient, this is no easy {{6}} . Sometimes parents get exhausted and frustrated and are unable to maintain a {{7}} and composed style with their kids. I understand this.

You’re only human, and sometimes your kids can {{8}} you just a little too far. And then the {{9}} happens: You lose your patience and either scream at your kids or say something that was a bit too {{10}} and does nobody any good. You wish that you could {{11}} the clock and start over, We’ve all been there.

{{12}} , even though it’s common, it’s important to keep in mind that in a single moment of fatigue, you can say something to your child that you may {{13}} for a long time. This may not only do damage to your relationship with your child but also {{14}} your child’s self-esteem.

If you consistently lose your {{15}} with your kids, then you are inadvertently modeling a lack of emotional control for your kids. We are all becoming increasingly aware of the {{16}} of modeling tolerance and patience for the younger generation. This is a skill that will help them all throughout life. In fact, the ability to emotionally regulate or maintain emotional control when {{17}} by stress is one of the most important of all life’s skills.

Certainly, it’s incredibly {{18}} to maintain patience at all times with your children. A more practical goal is to try, to the best of your ability, to be as tolerant and composed as you can when faced with {{19}} situations involving your children. I can promise you this: As a result of working toward this goal. you and your children will benefit and {{20}} from stressful moments feeling better physically and emotionally.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (92, 2, 2020, NULL, 'Rats and other animals need to be highly attuned to social signals from others so they can identify friends to cooperate with and enemies to avoid.To find out if this extends to non-living beings, Laleh Quinn at the University of California, San Diego, and her colleagues tested whether rats can detect social signals from robotic rats.

They housed eight adult rats with two types of robotic rat—one social and one asocial—for four days.The robot rats were quite minimalist, resembling a chunkier version of a computer mouse with wheels to move around and colourful markings.

During the experiment, the social robot rat followed the living rats around, played with the same toys, and opened cage doors to let trapped rats escape. Meanwhile, the asocial robot simply moved forwards and backwards and side to side.

Next, the researchers trapped the robots in cages and gave the rats the opportunity to release them by pressing a lever.Across 18 trials each, the living rats were 52 per cent more likely on average to set the social robot free than the asocial one. This suggests that the rats perceived the social robot as a genuine social being, says Quinn. The rats may have bonded more with the social robot because it displayed behaviors like communal exploring and playing. This could lead to the rats better remembering having freed it earlier, and wanting the robot to return the favour when they get trapped, she says .

“Rats have been shown to engage in multiple forms of reciprocal help and cooperation, including what is referred to as direct reciprocity where a rat will help another rat that has previously helped them,” says Quinn.

The readiness of the rats to befriend the social robot was surprising given its minimal design.The robot was the same size as a regular rat but resembled a simple plastic box on wheels. “We’d assumed we’d have to give it a moving head and tail, facial features, and put a scent on it to make it smell like a real rat, but that wasn’t necessary, ” says Janet Wiles at the University of Queensland in Australia, who helped with the research.

The finding shows how sensitive rats are to social cues, even when they come from basic robots. says Wiles. Similarly, children tend to treat robots as if they are fellow beings, even when they display only simple social signals. “We humans seem to be fascinated by robots, and it turns out other animals are too,” says Wiles.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (93, 2, 2020, NULL, 'It is true that CEO pay has gone up—top ones may make 300 times the pay of typical workers on average, and since the mid-1970s, CEO pay for large publicly traded American corporations has, by varying estimates, gone up by about 500%. The typical CEO of a top American corporation now makes about $18.9 million a year.

The best model for understanding the growth of CEO pay is that of limited CEO talent in a world where business opportunities for the top firms are growing rapidly. The efforts of America’ s highest-earning 1% have been one of the more dynamic elements of the global economy. It’s not popular to say. but one reason their pay has gone up so much is that CEOs really have upped their game relative to many other workers in the U.S. economy.

Today’ s CEO, at least for major American firms, must have many more skills than simply being able to “run the company.” CEOs must have a good sense of financial markets and maybe even how the company should trade in them .They also need better public relations skills than their predecessors, as the costs of even a minor slipup can be significant. Then there’s the fact that large American companies are much more globalized than ever before, with supply chains spread across a larger number of countries. To lead in that system requires knowledge that is fairly mind-boggling. Plus, virtually all major American companies are becoming tech companies, one way or another. Beyond this, major CEOs still have to do all the day-to-day work they have always done.

The common idea that high CEO pay is mainly about ripping people off doesn’t explain history very well. By most measures, corporate governance has become a lot tighter and more rigorous since the 1970s. Yet it is principally during this period of stronger governance that CEO pay has been high and rising.That suggests it is in the broader corporate interest to recruit top candidates for increasingly tough jobs.

Furthermore, the highest CEO salaries are paid to outside candidates, not to the cozy insider picks, another sign that high CEO pay is not some kind of depredation at the expense of the rest of the company. And the stock market reacts positively when companies tie CEO pay to, say, stock prices, a sign that those practices build up corporate value not just for the CEO.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (94, 2, 2020, NULL, 'Madrid was hailed as a public health beacon last November when it rolled out ambitious restrictions on the most polluting cars. Seven months and one election day later, a new conservative city council suspended enforcement of the clean air zone, a first step toward its possible demise.

Mayor José Luis Martinez-Almeida made opposition to the zone a centrepiece of his election campaign, despite its success in improving air quality. A judge has now overruled the city’s decision to stop levying fines, ordering them reinstated. But with legal battles ahead, the zone’s future looks uncertain at best.

Among other weaknesses, the measures cities must employ when left to tackle dirty air on their own are politically contentious, and therefore vulnerable. That’s because they inevitably put the costs of cleaning the air on to individual drivers—who must pay fees or buy better vehicles—rather than on to the car manufacturers whose cheating is the real cause of our toxic pollution.

It’s not hard to imagine a similar reversal happening in London. The new ultra-low emission zone (Ulez) is likely to be a big issue in next year''s mayoral election. And if Sadiq khan wins and extends it to the North and South Circular roads in 2021 as he intends, it is sure to spark intense opposition from the far larger number of motorists who will then be affected.

It''s not that measures such as London’s Ulez are useless. Far from it. Local officials are using the levers that are available to them to safeguard residents’ health in the face of a serious threat. The zones do deliver some improvements to air quality, and the science tells us that means real health benefits—fewer heart attacks, strokes and premature births, less cancer, dementia and asthma. Fewer untimely deaths.

But mayors and councilors can only do so much about a problem that is far bigger than any one city or town. They are acting because national governments — Britain’s and others across Europe—have failed to do so.

Restrictions that keep highly polluting cars out of certain areas — city centres, “school streets”, even individual roads — are a response to the absence of a larger effort to properly enforce existing regulations and require auto companies to bring their vehicles into compliance. Wales has introduced special low speed limits to minimise pollution. We’re doing everything but insist that manufacturers clean up their cars.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (95, 2, 2020, NULL, 'Now that members of Generation Z are graduating college this spring—the most commonly-accepted definition says this generation was born after 1995, give or take a year—the attention has been rising steadily in recent weeks. Gen Zs are about to hit the streets looking for work in a labor market that’s tighter than it''s been in decades. And employers are planning on hiring about 17 percent more new graduates for jobs in the U.S. this year than last, according to a survey conducted by the National Association of Colleges and Employers. Everybody wants to know how the people who will soon inhabit those empty office cubicles will differ from those who came before them.

If “entitled” is the most common adjective, fairly or not, applied to millennials (those born between 1981 and 1995), the catchwords for Generation Z are practical and cautious. According to the career counselors and experts who study them, Generation Zs are clear-eyed, economic pragmatists. Despite graduating into the best economy in the past 50 years, Gen Zs know what an economic train wreck looks like. They were impressionable kids during the crash of 2008, when many of their parents lost their jobs or their life savings or both. They aren''t interested in taking any chances. The booming economy seems to have done little to assuage this underlying generational sense of anxious urgency, especially for those who have college debt. College loan balances in the U.S. now stand at a record $1.5 trillion, according to the Federal Reserve.

One survey from Accenture found that 88 percent of graduating seniors this year chose their major with a job in mind. In a 2019 survey of University of Georgia students, meanwhile, the career office found the most desirable trait in a future employer was the ability to offer secure employment (followed by professional development and training, and then inspiring purpose). Job security or stability was the second most important career goal(work-life balance was number one), followed by a sense of being dedicated to a cause or to feel good about serving the greater good.

That’s a big change from the previous generation. “Millennials wanted more flexibility in their lives,” notes Tanya Michelsen, Associate Director of YouthSight, a UK-based brand manager that conducts regular 60-day surveys of British youth, in findings that might just as well apply to American youth. “Generation Zs are looking for more certainty and stability, because of the rise of the gig economy. They have troubles seeing a financial future and they are quite risk averse.”', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (96, 2, 2020, NULL, 'Five Ways to Win Over Everyone in the Office

Is it possible to like everyone in your office? Think about how tough it is to get together 15 people, much less 50, who all get along perfectly. But unlike in friendships, you need coworkers. You work with them every day, and you depend on them just as they depend on you. Here are some ways that you can get the whole office on your side.

{{41}}

If you have a bone to pick with someone in your workplace, you may try to stay tight-lipped around them. But you won’t be helping either one of you. A Harvard Business School study found that observers consistently rated those who were upfront about themselves more highly, while those who hid lost trustworthiness. The lesson is not that you should make your personal life an open book, but rather, when given the option to offer up details about yourself or studiously stash them away, you should just be honest.

{{42}}

Just as important as being honest about yourself is being receptive to others. We often feel the need to tell others how we feel, whether it''s a concern about a project, a stray thought, or a compliment. Those are all valid, but you need to take time to hear out your coworkers, too. In fact, rushing to get your own ideas out there can cause colleagues to feel you don’t value their opinions. Do your best to engage coworkers in a genuine, back-and-forth conversation, rather than prioritizing your own thoughts.

{{43}}

It''s common to have a “cubicle mate” or special confidant in a work setting. But in addition to those trusted coworkers, you should expand your horizons and find out about all the people around you. Use your lunch and coffee breaks to meet up with colleagues you don’t always see. Find out about their lives and interests beyond the job. It requires minimal effort and goes a long way. This will help to grow your internal network, in addition to being a nice break in the work day.

{{44}}

Positive feedback is important for anyone to hear. And you don’t have to be someone’s boss to tell them they did an exceptional job on a particular project. This will help engender good will in others. But don''t overdo it or be fake about it. One study found that people responded best to comments that shifted from negative to positive, possibly because it suggested they had won somebody over.

{{45}}

This one may be a bit more difficult to pull off, but it can go a long way to achieving results. Remember in dealing with any coworker what they appreciate from an interaction. Watch out for how they verbalize with others. Some people like small talk in a meeting before digging into important matters, while others are more straightforward. Jokes that work on one person won’t necessarily land with another. So, adapt your style accordingly to type. Consider the person that you’re dealing with in advance and what will get you to your desired outcome.', 'text', NULL, '{"A": "Give compliments, just not too many", "B": "Put on a good face, always", "C": "Tailor your interactions", "D": "Spend time with everyone", "E": "Reveal, don’t hide, information", "F": "Slow down and listen", "G": "Put yourselves in others’ shoes"}'::jsonb, '{"gtype": "heading_matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (97, 3, 2020, NULL, 'It''s almost impossible to go through life without experiencing some kind of failure. But, the wonderful thing about failure is that it''s entirely up to us to decide how to look at it.

We can choose to see failure as “the end of the world”. Or, we can look at failure as the incredible learning experience that it often is. Every time we fail at something, we can choose to look for the lesson we’re meant to learn. These lessons are very important; they’re how we grow, and how we keep from making that same mistake again. Failures stop us only if we let them.

Failure can also teach us things about ourselves that we would never have learned otherwise. For instance, failure can help you discover how strong a person you are. Failing at something can help you discover your truest friends, or help you find unexpected motivation to succeed.', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (98, 4, 2020, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (99, 4, 2020, NULL, NULL, 'text', 'en2/2020-2/2020-2-q48.jpg', NULL, '{"gtype": "writing", "images": ["assets/2020-2-q48.jpg"]}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (100, 1, 2021, NULL, 'It’s not difficult to set targets for staff. It is much harder, {{1}} , to understand their negative consequences. Most work-related behaviors have multiple components. {{2}} one and the others become distorted.

Travel on a London bus and you’ll {{3}} see how this works with drivers.Watch people get on and show their tickets.Are they carefully inspected? Never. Do people get on without paying? Of course! Are there inspectors to {{4}} that people have paid? Possibly, but very few.And people who run for the bus? They are {{5}} . How about jumping lights? Buses do so almost as frequently as cyclists.

Why? Because the target is {{6}} . People complained that buses were late and infrequent. {{7}} , the number of buses and bus lanes were increased,and drivers were {{8}} or punished according to the time they took. And drivers hit these targets. But they {{9}} hit cyclists. If the target was changed to {{10}} , you would have more inspectors and more sensitive pricing. If the criterion changed to safety, you would get more {{11}} drivers who obeyed traffic laws. But both these criteria would be at the expense of time.

There is another {{12}} : people became immensely inventive in hitting targets. Have you {{13}} that you can leave on a flight an hour late but still arrive on time? Tailwinds? Of course not! Airlines have simply changed the time a {{14}} is meant to take.A one-hour flight is now billed as a two-hour flight.

The {{15}} of the story is simple. Most jobs are multidimensional, with multiple criteria. Choose one criterion and you may well {{16}} others.Everything can be done faster and made cheaper, but there is a {{17}} . Setting targets can and does have unforeseen negative consequences.

This is not an argument against target-setting. But it is an argument for exploring consequences first.All good targets should have multiple criteria {{18}} critical factors such as time, money, quality and customer feedback.The trick is not only to {{19}} just one or even two dimensions of the objective, but also to understand how to help people better {{20}} the objective.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (101, 2, 2021, 'Text 1', '“Reskilling” is something that sounds like a buzzword but is actually a requirement if we plan to have a future where a lot of would-be workers do not get left behind. We know we are moving into a period where the jobs in demand will change rapidly, as will the requirements of the jobs that remain.Research by the World Economic Forum finds that on average 42 per cent of the“core skills”within job roles will change by 2022.That is a very short timeline.

The question of who should pay for reskilling is a thorny one.For individual companies, the temptation is always to let go of workers whose skills are no longer in demand and replace them with those whose skills are.That does not always happen. AT&T is often given as the gold standard of a company who decided to do a massive reskilling program rather than go with a fire-and-hire strategy.Other companies including Amazon and Disney had also pledged to create their own plans.When the skills mismatch is in the broader economy though, the focus usually turns to government to handle.Efforts in Canada and elsewhere have been arguably languid at best, and have given us a situation where we frequently hear of employers begging for workers, even at times and in regions where unemployment is high.

With the pandemic, unemployment is very high indeed. In February,at 3.5 per cent and 5.5 per cent respectively, unemployment rates in Canada and the United States were at generational lows and worker shortages were everywhere.As of May, those rates had spiked up to 13.3 per cent and 13.7 per cent,and although many worker shortages had disappeared, not all had done so.In the medical field, to take an obvious example, the pandemic meant that there were still clear shortages of doctors, nurses and other medical personnel.

Of course, it is not like you can take an unemployed waiter and train him to be a doctor in a few weeks, no matter who pays for it.But even if you cannot close that gap, maybe you can close others, and doing so would be to the benefit of all concerned.That seems to be the case in Sweden: When forced to furlough 90 per cent of their cabin staff, Scandinavian Airlines decided to start up a short retraining program that reskilled the laid-off workers to support hospital staff.The effort was a collective one and involved other companies as well as a Swedish university.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (102, 2, 2021, 'Text 2', 'With the global population predicted to hit close to 10 billion by 2050, and forecasts that agricultural production in some regions will need to nearly double to keep pace, food security is increasingly making headlines.In the UK, it has become a big talking point recently too, for a rather particular reason: Brexit.

Brexit is seen by some as an opportunity to reverse a recent trend towards the UK importing food. The country produces only about 60 per cent of the food it eats, down from almost three-quarters in the late 1980s.A move back to self-sufficiency ， the argument goes, would boost the farming industry, political sovereignty and even the nation’s health.Sounds great — but how feasible is this vision?

According to a report on UK food production from the University of Leeds,UK, 85 per cent of the country’s total land area is associated with meat and dairy production.That supplies 80 per cent of what is consumed, so even covering the whole country in livestock farms wouldn’t allow us to cover all our meat and dairy needs.

There are many caveats to those figures,but they are still grave.To become much more self-sufficient, the UK would need to drastically reduce its consumption of animal foods, and probably also farm more intensively — meaning fewer green fields and more factory-style production.

But switching to a mainly plant-based diet wouldn’t help.There is a good reason why the UK is dominated by animal husbandry: most of its terrain doesn’t have the right soil or climate to grow crops on a commercial basis.Just 25 per cent of the country’s land is suitable for crop-growing, most of which is already occupied by arable fields.Even if we converted all the suitable land to fields of fruit and veg — which would involve taking out all the nature reserves and removing thousands of people from their homes — we would achieve only a 30 per cent boost in crop production.

Just 23 per cent of the fruit and vegetables consumed in the UK are currently home-grown, so even with the most extreme measures we could meet only 30 per cent of our fresh produce needs.That is before we look for the space to grow the grains, sugars, seeds and oils that provide us with the vast bulk of our current calorie intake.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (103, 2, 2021, 'Text 3', 'When Microsoft bought task management app Wunderlist and mobile calendar Sunrise in 2015,it picked two newcomers that were attracting considerable buzz in Silicon Valley.Microsoft’s own Office dominates the market for “productivity” software, but the start-ups represented a new wave of technology designed from the ground up for the smartphone world.

Both apps, however, were later scrapped, after Microsoft said it had used their best features in its own products.Their teams of engineers stayed on,making them two of the many “ acqui-hires”that the biggest companies have used to feed their great hunger for tech talent.

To Microsoft’s critics,the fates of Wunderlist and Sunrise are examples of a remorseless drive by Big Tech to chew up any innovative companies that lie in their path. “They bought the seedlings and closed them down,” complained Paul Arnold, a partner at San Francisco-based Switch Ventures, putting an end to businesses that might one day turn into competitors.Microsoft declined to comment.

Like other start-up investors, Mr. Arnold’s own business often depends on selling start-ups to larger tech companies, though he admits to mixed feelings about the result: “I think these things are good for me, if I put my selfish hat on.But are they good for the American economy?I don’t know.”

The US Federal Trade Commission says it wants to find the answer to that question.This week, it asked the five most valuable US tech companies for information about their many small acquisitions over the past decade.Although only a research project at this stage, the request has raised the prospect of regulators wading into early-stage tech markets that until now have been beyond their reach.

Given their combined market value of more than $5.5 trillion, rifling through such small deals—many of them much less prominent than Wunderlist and Sunrise— might seem beside the point.Between them, the five biggest tech companies have spent an average of only $3.4 billion a year on sub- $ 1 billion acquisitions over the past five years—a drop in the ocean compared with their massive financial reserves, and the more than $130 billion of venture capital that was invested in the US last year.

However, critics say the big companies use such deals to buy their most threatening potential competitors before their businesses have a chance to gain momentum, in some cases as part of a“ buy and kill”tactic to simply close them down.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (104, 2, 2021, 'Text 4', 'We’re fairly good at judging people based on first impressions, thin slices of experience ranging from a glimpse of a photo to five-minute interaction, and deliberation can be not only extraneous but intrusive.In one study of the ability she called“thin slicing,” the late psychologist Nalini Ambady asked participants to watch silent 10-second video clips of professors and to rate the instructor’s overall effectiveness.Their ratings correlated strongly with students’ end-of-semester ratings. Another set of participants had to count backward from 1,000 by nines as they watched the clips, occupying their conscious working memory.Their ratings were just as accurate, demonstrating the intuitive nature of the social processing.

Critically, another group was asked to spend a minute writing down reasons for their judgment, before giving the rating.Accuracy dropped dramatically. Ambady suspected that deliberation focused them on vivid but misleading cues, such as certain gestures or utterances, rather than letting the complex interplay of subtle signals form a holistic impression.She found similar interference when participants watched 15-second clips of pairs of people and judged whether they were strangers, friends, or dating partners.

Other research shows we’re better at detecting deception from thin slices when we rely on intuition instead of reflection. “It’s as if you’re driving a stick shift,” says Judith Hall, a psychologist at Northeastern University, “and if you start thinking about it too much, you can’t remember what you’re doing. But if you go on automatic pilot,you’re fine.Much of our social life is like that.”

Thinking too much can also harm our ability to form preferences.College students’ ratings of strawberry jams and college courses aligned better with experts’ opinions when the students weren’t asked to analyze their rationale.And people made car-buying decisions that were both objectively better and more personally satisfying when asked to focus on their feelings rather than on details, but only if the decision was complex—when they had a lot of information to process.

Intuition’s special powers are unleashed only in certain circumstances.In one study,participants completed a battery of eight tasks, including four that tapped reflective thinking (discerning rules, comprehending vocabulary) and four that tapped intuition and creativity (generating new products or figures of speech).Then they rated the degree to which they had used intuition (“gut feelings,” “ hunches,” “my heart”).Use of their gut hurt their performance on the first four tasks, as expected, and helped them on the rest. Sometimes the heart is smarter than the head.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (105, 2, 2021, NULL, 'How to disagree with someone more powerful than you

Your boss proposes a new initiative you think won’t work. Your senior colleague outlines a project timeline you believe is unrealistic. What do you say when you disagree with someone who has more power than you do? How do you decide whether it’s worth speaking up? And if you do, what exactly should you say? Here''s how to disagree with someone more powerful than you.

{{41}}

You may decide it’s best to hold off on voicing your opinion. Maybe you haven’t finished thinking the problem through, or you want to get a clearer sense of what the group thinks.If you think other people are going to disagree, too, you might want to gather your army first. People can contribute experience or information to your thinking—all the things that would make the disagreement stronger or more valid. It’s also a good idea to delay the conversation if you are in a meeting or other public space. Discussing the issue in private will make the powerful person feel less threatened.

{{42}}

Before you share your thoughts, think about what the powerful person cares about—it may be the credibility of their team or getting a project done on time.You’re more likely to be heard if you can connect your disagreement to a higher purpose. When you do speak up, don’t assume the link will be clear. You’ll want to state it overtly, contextualizing your statements so that you’re seen not as a disagreeable subordinate but as a colleague who’s trying to advance a common objective. The discussion will then become more like a chess game than a boxing match.

{{43}}

This step may sound overly deferential, but it’s a smart way to give the powerful person psychological safety and control. You can say something like, “I know we seem to be moving toward a first-quarter commitment here.I have reasons to think that won’t work.I’d like to lay out my reasoning. Would that be OK?” This gives the person a choice, allowing him to verbally opt in. And, assuming he says yes, it will make you feel more confident about voicing your disagreement.

{{44}}

You might feel your heart racing or your face turning red, but do whatever you can to remain neutral in both your words and actions. When your body language communicates reluctance or anxiety, it undercuts the message.It sends a mixed message,and your counterpart gets to choose what signals to read. Deep breaths can help,as can speaking more slowly and deliberately. When we feel panicky, we tend to talk louder and faster. Simply slowing the pace and talking in an even tone helps the other person cool down and does the same for you. It also makes you seem confident, even if you aren’t.

{{45}}

Emphasize that you’re only offering your opinion, not gospel truth.It may be a well-informed, well-researched opinion, but it’s still an opinion, so talk tentatively and slightly understate your confidence. Instead of saying: “If we set an end-of-quarter deadline, we will never make it,” say, “ This is just my opinion, but I don’t see how we will make that deadline.” Having asserted your opinion (as a position, not as a fact),demonstrate equal curiosity about other views. Remind the person that this is your point of view, and then invite critique. Be open to hearing other opinions.', 'text', NULL, '{"A": "Stay calm.", "B": "Stay humble.", "C": "Decide whether to wait.", "D": "Be realistic about the risks.", "E": "Don’t make judgements.", "F": "Identify a shared goal.", "G": "Ask permission to disagree."}'::jsonb, '{"gtype": "heading_matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (106, 3, 2021, NULL, 'We tend to think that friends and family members are our biggest sources of connection,laughter, and warmth. While that may well be true, researchers have also recently found that interacting with strangers actually brings a boost in mood and feelings of belonging that we didn’t expect.

In one series of studies, researchers instructed Chicago-area commuters using public transportation to strike up a conversation with someone near them. On average, participants who followed this instruction felt better than those who had been told to stand or sit in silence. The researchers also argued that when we shy away from casual interactions with strangers, it is often due to a misplaced anxiety that they might not want to talk to us. Much of the time,however, this belief is false.As it turns out, many people are actually perfectly willing to talk — and may even be flattered to receive your attention.', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (107, 4, 2021, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (108, 4, 2021, NULL, NULL, 'text', 'en2/2021-2/2021-2-q48.jpg', NULL, '{"gtype": "writing", "images": ["assets/2021-2-q48.jpg"]}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (109, 1, 2022, NULL, 'Harlan Coben believes that if you’re a writer, you’ll find the time; and that if you can’t find the time, then writing isn’t a priority and you’re not a writer. For him writing is a {{1}} job—a job like any other. He has {{2}} it with plumbing, pointing out that a plumber doesn’t wake up and say that he can’t work with pipes today.

{{3}} , like most writers these days, you’re holding down a job to pay the bills, it’s not {{4}} to find the time to write. But it’s not impossible. It requires determination and single-mindedness. {{5}} that most bestselling authors began writing when they were doing other things to earn a living. And today, even writers who are fairly {{6}} often have to do other work to {{7}} their writing income.

As Harlan Coben has suggested, it’s a {{8}} of priorities. To make writing a priority, you’ll have to {{9}} some of your day-to-day activities and some things you really enjoy. Depending on your {{10}} and your lifestyle, that might mean spending less time watching television or listening to music, though some people can write {{11}} they listen to music. You might have to {{12}} the amount of exercise or sport you do. You’ll have to make social media an {{13}} activity rather than a daily, time-consuming {{14}} . There’ll probably have to be less socialising with your friends and less time with your family. Ifs a {{15}} learning curve and it won’t always make you popular.

There’s just one thing you should try to keep at least some time for, {{16}} your writing—and that’s reading. Any writer needs to read as much and as widely as they can; it’s the one {{17}} supporter—something you can’t do without.

Time is finite. The older you get, the {{18}} it seems to go. We need to use it as carefully and as {{19}} as we can, that means prioritising our activities so that we spend most time on the things we really want to do. If you''re a writer, that means— {{20}} writing.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (110, 2, 2022, 'Text 1', 'On a recent sunny day, 13,000 chickens roam over Larry Brown’s 40 windswept acres in Shiner, Texas. Some rest in the shade of a parked car. Others drink water with the cows. This all seems random, but it''s by design, part of what the $ 6.1 billion U.S. egg industry bets will be its next big thing: climate-friendly eggs.

These eggs, which are making their debut now on shelves for as much as $ 8 a dozen, are still labeled organic and animal-friendly, but they’re also from birds that live on farms using regenerative agriculture—special techniques to cultivate rich soils that can trap greenhouse gases. Such eggs could be marketed as helping to fight climate change.

“I’m excited about our progress,” says Brown, who harvests eggs for Denver-based Nest Fresh Eggs and is adding more cover crops that draw worms and crickets for the chickens to eat. The birds’ waste then fertilizes fields. Such improvements “allow our hens to forage for higher-quality natural feed that will be good for the land, the hens, and the eggs that we supply to our customers.”

The egg industry’s push is the first major test of whether animal products from regenerative farms can become the next premium offering. In barely more than a decade, organic eggs went from being dismissed as a niche product in natural foods stores to being sold at Walmart. More recently there were similar doubts about probiotics and plant-based meats, but both have exploded into major supermarket categories. If the sustainable-egg rollout is successful, it could open the floodgates for regenerative beef, broccoli, and beyond.

Regenerative products could be a hard sell, because the concept is tough to define quickly, says Julie Stanton, associate professor of agricultural economics at Pennsylvania State University Brandywine. Such farming also brings minimal, if any, improvement to the food products (though some producers say their eggs have more protein).

The industry is betting that the same consumers paying more for premium attributes such as free-range, non-GMO, and pasture-raised eggs will embrace sustainability. Surveys show that younger generations are more concerned about climate change, and some of the success of plant-based meat can be chalked up to shoppers wanting to signal their desire to protect the environment. Young adults “ really care about the planet,” says John Brunnquell, president of Egg Innovations. “ They are absolutely altering the food chain beyond what I think even they understand what they’re doing.”', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (111, 2, 2022, 'Text 2', 'More Americans are opting to work well into retirement, a growing trend that threatens to upend the old workforce model.

One in three Americans who are at least 40 have or plan to have a job in retirement to prepare for a longer life, according to a survey conducted by Harris Poll for TD Ameritrade. Even more surprising is that more than half of “unretirees”—those who plan to work in retirement or went back to work after retiring—said they would be employed in their later years even if they had enough money to settle down, the survey showed.

Financial needs aren’t the only culprit for the “unretirement” trend. Other reasons, according to the study, include personal fulfillment such as staying mentally fit, preventing boredom or avoiding depression. About 72% of “unretiree” respondents said that they would return to work once retired to keep mentally fit while 59% said it would be tied to making ends meet.

“The concept of retirement is evolving,” said Christine Russell, senior manager of retirement at TD Ameritrade. “It’s not just about finances. The value of work is also driving folks to continue working past retirement.”

One reason for the change in retirement patterns: Americans are living longer. The share of the population 65 and older was 16% in 2018, up 32% from the prior year, according to the US. Census Bureau. That’s also up 302% since 2010. Older Americans are also the fastest-growing segment of the US. workforce, and boomers are expected to live longer than previous generations. The percentage of retirement-age people in the labor force has doubled over the past three decades. About 20% of people 65 and older were in the workforce in February, up from an all-time low of 10% in January 1985, according to money manager United Income.

Because of longer life spans, Americans are also boosting their savings to preserve their nest eggs, the TD Ameritrade study showed, which surveyed 2000 adults between 40 to 79. Six in 10 “unretirees” are increasing their savings in anticipation of a longer life, according to the survey. Among the most popular ways they are doing this, the company said, is by reducing their overall expenses, securing life insurance or maximizing their contributions to retirement accounts.

Unfortunately, many people who are opting to work in retirement are preparing to do so because they are worried about making ends meet in their later years, said Brent Weiss, a co-founder at Baltimore-based financial-planning firm Facet Wealth. He suggested that preretirees should speak with a financial adviser to set long-term financial goals.

“The most challenging moments in life are getting married, starting a family and ultimately retiring,” Weiss said. “It’s not just a financial decision, but an emotional one. Many people believe they can’t retire”', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (112, 2, 2022, 'Text 3', 'We have all encountered them, in both our personal and professional lives. Think about the times you felt tricked or frustrated by a membership or subscription that had a seamless sign-up process but was later difficult to cancel. Something that should be simple and transparent can be complicated, intentionally or unintentionally, in ways that impair consumer choice. These are examples of dark patterns.

First coined in 2010 by user experience expert Harry Brignull, “ dark patterns” is a catch-all term for practices that manipulate user interfaces to influence the decision-making ability of users. Brignull identifies 12 types of common dark patterns, ranging from misdirection and hidden costs to “roach motel,” where a user experience seems easy and intuitive at the start, but turns difficult when the user tries to get out.

In a 2019 study of 53,000 product pages and 11,000 websites, researchers found that about one in 10 employs these design practices. Though widely prevalent, the concept o f dark patterns is still not well understood. Business and nonprofit leaders should be aware of dark patterns and try to avoid the gray areas they engender.

Where is the line between ethical, persuasive design and dark patterns? Businesses should engage in conversations with IT, compliance, risk, and legal teams to review their privacy policy, and include in the discussion the customer/user experience designers and coders responsible for the company’s user interface, as well as the marketers and advertisers responsible for sign-ups, checkout baskets, pricing, and promotions. Any or all these teams can play a role in creating or avoiding “digital deception.”

Lawmakers and regulators are slowly starting to address the ambiguity around dark patterns, most recently at the state level. In March, the California Attorney General announced the approval of additional regulations under the California Consumer Privacy Act (CCPA) that “ensure that consumers will not be confused or misled when seeking to exercise their data privacy rights.” The regulations aim to ban dark patterns— this means prohibiting companies from using u confusing language or unnecessary steps such as forcing them to click through multiple screens or listen to reasons why they shouldn’t opt out.”

As more states consider promulgating additional regulations, there is a need for greater accountability from within the business community. Dark patterns also can be addressed on a self-regulatory basis, but only if organizations hold themselves accountable, not just to legal requirements but also to industry best practices and standards.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (113, 2, 2022, 'Text 4', 'Although ethics classes are common around the world, scientists are unsure if their lessons can actually change behavior; evidence either way is weak, relying on contrived laboratory tests or sometimes unreliable self-reports. But a new study published in Cognition found that, in at least one real-world situation, a single ethics lesson may have had lasting effects.

The researchers investigated one class session’s impact on eating meat. They chose this particular behavior for three reasons, according to study co-author Eric Schwitzgebel, a philosopher at the University of California, Riverside: students’ attitudes on the topic are variable and unstable, behavior is easily measurable, and ethics literature largely agrees that eating less meat is good because it reduces environmental harm and animal suffering. Half of the students in four large philosophy classes read an article on the ethics of factory-farmed meat, optionally watched an 11-minute video on the topic and joined a 50-minute discussion. The other half focused on charitable giving instead. Then, unknown to the students, the researchers studied their anonymized meal-card purchases for that semester—nearly 14,000 receipts for almost 500 students.

Schwitzgebel predicted the intervention would have no effect; he had previously found that ethics professors do not differ from other professors on a range of behaviors, including voting rates, blood donation and returning library books. But among student subjects who discussed meat ethics, meal purchases containing meat decreased from 52 to 45 percent—and this effect held steady for the study’s duration of several weeks. Purchases from the other group remained at 52 percent.

“That’s actually a pretty large effect for a pretty small intervention,” Schwitzgebel says. Psychologist Nina Strohminger at the University of Pennsylvania, who was not involved in the study, says she wants the effect to be real but cannot rule out some unknown confounding variable. And if real, she notes, it might be reversible by another nudge: “Easy come, easy go.”

Schwitzgebel suspects the greatest impact came from social influence-classmates or teaching assistants leading the discussions may have shared their own vegetarianism, showing it as achievable or more common. Second, the video may have had an emotional impact. Least rousing, he thinks, was rational argument, although his co-authors say reason might play a bigger role. Now the researchers are probing the specific effects of teaching style, teaching assistants’ eating habits and students’ video exposure. Meanwhile, Schwitzgebel—who had predicted no effect—will be eating his words.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (114, 2, 2022, NULL, 'How to Get Active Again

Getting back into exercise can be a challenge in the best of times, but with gyms and in-person exercise classes off-limits to many people these days, it can be tricky to know where to start. And it’s important to get the right dose of activity. “Too much too soon either results in injury or burnout,” says Mary Yoke, PhD, a faculty member in the kinesiology department at Indiana University in Bloomington. The following simple strategies will help you return to exercise safely after a break.

{{41}}

Don’t try to go back to what you were doing before your break. If you were walking 3 miles a day, playing 18 holes of golf three times a week, or lifting 10-pound dumbbells for three sets of 10 reps, reduce activity to half a mile every other day, or nine holes of golf once a week with short walks on other days, or use 5-pound dumbbells for one set of 10 reps. Increase time, distance, and intensity gradually. “This isn’t something you can do overnight,” says Keri L. Denay, MD, lead author of a recent American College of Sports Medicine advisory that encourages Americans to not overlook the benefits of activity during the pandemic. But you will reap benefits such as less anxiety and improve sleep right away.

{{42}}

If you’re breathing too hard to talk in complete sentences, back off. If you feel good, go a little longer or faster. Feeling wiped out after a session? Go easier next time. And stay alert to serious symptoms, such as chest pain or pressure, severe shortness of breath or dizziness, or faintness, and seek medical attention immediately.

{{43}}

Consistency is the key to getting stronger and building endurance and stamina. Ten minutes of activity per day is a good start, says Marcus Jackovitz, DPT, a physical therapist at the University of Miami Hospital. All the experts we spoke with highly recommend walking because ifs the easiest, most accessible form of exercise. Althoughit can be a workout on its own, if your goal is to get back to Zumba classes, tennis, cycling, or any other activity, walking is also a great first step.

{{44}}

Even if you can’t yet do a favorite activity, you can practice the moves. With or without a club or racket, swing like you’re hitting the ball. Paddle like you’re in a kayak or canoe. Mimic your favorite swimming strokes. The action will remind you of the joy the activity brought you and prime your muscles for when you can get out there again.

{{45}}

Exercising with others “ can keep you accountable and make it more fun, so you’re more likely to do it again,” Jackovitz says. You can do activities such as golf and tennis or take a walk with others and still be socially distant. But when you can’t connect in person, consider using technology. Chat on the phone with a friend while you walk around your neighborhood. FaceTime with a relative as you strength train or stretch at home. You can also join a livestream or on-demand exercise class.', 'text', NULL, '{"A": "Make It a Habit.", "B": "Don’t Go It Alone.", "C": "Start Low, Go Slow.", "D": "Talk With Your Doctor.", "E": "Listen to Your Body.", "F": "Go Through the Motions.", "G": "Round Out Your Routine."}'::jsonb, '{"gtype": "heading_matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (115, 3, 2022, NULL, 'Although we try our best, sometimes our paintings rarely turn out as originally planned. Changes in the light, the limitations of your painting materials, and the lack of experience and technique mean that what you start out trying to achieve may not come to life the way that you expected.

Although this can be frustrating and disappointing, it turns out that this can actually be good for you. Unexpected results have two benefits: you pretty quickly learn to deal with disappointment, and realise that when one door closes, another opens. You also quickly learn to adapt and come up with creative solutions to the problems the painting presents, and thinking outside the box will become your second nature.

In fact, creative problem-solving skills are incredibly useful in daily life, with which you’re more likely to be able to find a solution when a problem arises.', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (116, 4, 2022, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (117, 4, 2022, NULL, NULL, 'text', 'en2/2022-2/2022-2-q48.jpg', NULL, '{"gtype": "writing", "images": ["assets/2022-2-q48.jpg"]}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (118, 1, 2023, NULL, 'Here’s a common scenario that any number of entrepreneurs face today: you’re the CEO of a small business, and though you’re making a nice {{1}} , you need to find a way to take it to the next level. What you need to do is {{2}} growth by establishing a growth team. A growth team is made up of members from different departments within your company, and it harnesses the power of collaboration to focus {{3}} on finding ways to grow.

Let’s look at a real-world {{4}} . Prior to forming a growth team, the software company BitTorrent had 50 employees working in the {{5}} departments of engineering, marketing and product development. This brought them good results until 2012, when their growth plateaued. The {{6}} was that too many customers were using the basic, free version of their product. And {{7}} improvements to the premium, paid version, few people were making the upgrade.

Things changed, {{8}} , when an innovative project-marketing manager came aboard, {{9}} a growth team and sparked the kind of {{10}} perspective they needed. By looking at engineering issues from a marketing point of view, it became clear that the {{11}} of upgrades wasn’t due to a quality issue. Most customers were simply unaware of the premium version and what it offered.

Armed with this {{12}} , the marketing and engineering teams joined forces to raise awareness by prominently {{13}} the premium version to users of the free version. {{14}} , upgrades skyrocketed, and revenue increased by 92 percent.

But in order for your growth team to succeed, it needs to have a strong leader. It needs someone who can {{15}} the interdisciplinary team and keep them on course for improvement. This leader will {{16}} the target area, set clear goals and establish a time frame for the {{17}} of these goals.

The growth leader is also {{18}} for keeping the team focused on moving forward and steering them clear of distractions. {{19}} attractive, new ideas can be distracting; the team leader must recognize when these ideas don’t {{20}} the current goal and need to be put on the back burner.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (119, 2, 2023, 'Text 1', 'In the quest for the perfect lawn, homeowners across the country are taking a shortcut—and it is the environment that is paying the price. About eight million square metres of plastic grass is sold each year but opposition has now spread to the highest gardening circles. The Chelsea Flower Show has banned fake grass from this year’s event, declaring it to be not part of its ethos. The Royal Horticultural Society (RHS), which runs the annual show in west London, says it has introduced the ban because of the damage plastic grass does to the environment and biodiversity.

Ed Home, of the RHS, said: “We launched our sustainability strategy last year and fake grass is just not in line with our ethos and views on plastic. We recommend using real grass because of its environmental benefits, which include supporting wildlife, alleviating flooding and cooling the environment.”

The RHS’s decision comes as campaigners try to raise awareness of the problems fake grass causes. A Twitter account, which claims to “cut through the greenwash” of artificial grass, already has more than 20,000 followers. It is trying to encourage people to sign two petitions, one calling for a ban on the sale of plastic grass and another calling for an “ecological damage” tax on such lawns. They have gathered 7,276 and 11,282 signatures.

However, supporters of fake grass point out that there is also an environmental impact with natural lawns, which need mowing and therefore usually consume electricity or petrol. The industry also points out that real grass requires considerable amounts of water, weed killer or other treatments and that people who lay fake grass tend to use their garden more. The industry also claims that people who lay fake grass spend an average of £500 on trees or shrubs for their garden, which provides habitat for insects.

In response to another petition last year about banning fake lawns, which gathered 30,000 signatures, the government responded that it has “no plans to ban the use of artificial grass”.

It added: “We prefer to help people and organisations make the right choice rather than legislating on such matters. However, the use of artificial grass must comply with the legal and policy safeguards in place to protect biodiversity and ensure sustainable drainage, while measures such as the strengthened biodiversity duty should serve to encourage public authorities to consider sustainable alternatives.”', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (120, 2, 2023, 'Text 2', 'It’s easy to dismiss as absurd the federal government’s ideas for plugging the chronic funding gap of our national parks. Can anyone really think ifs a good idea to allow Amazon deliveries to your tent in Yosemite or food trucks to line up under the redwood trees at Sequoia National Park?

But the government is right about one thing: U.S. national parks are in crisis. Collectively, they have a maintenance backlog of more than $ 12 billion. Roads, trails, restrooms, visitor centers and other infrastructure are crumbling.

But privatizing and commercializing the campgrounds would not be a cure-all. Campgrounds are a tiny portion of the overall infrastructure backlog, and businesses in the parks hand over, on average, only about 5% of their revenues to the National Park Service.

Moreover, increased privatization would certainly undercut one of the major reasons why 300 million visitors come to the parks each year: to enjoy nature and get a break from the commercial drumbeat that overwhelms daily life.

The real problem is that the parks have been chronically starved of funding. An economic survey of 700 U.S. taxpayers found that people would be willing to pay a significant amount of money to make sure the parks and their programs are kept intact. Some 81% of respondents said they would be willing to pay additional taxes for the next 10 years to avoid any cuts to the national parks.

The national parks provide great value to U.S. residents both as places to escape and as symbols of nature. On top of this, they produce value from their extensive educational programs, their positive impact on the climate through carbon sequestration, their contribution to our cultural and artistic life, and of course through tourism. The parks also help keep America’s past alive, working with thousands of local jurisdictions around the country to protect historical sites and to bring the stories of these places to life.

The parks do all this on a shoestring. Congress allocates only $ 3 billion a year to the national park system—an amount that has been flat since 2001 (in inflation-adjusted dollars) with the exception of a onetime boost in 2009. Meanwhile, the number of annual visitors has increased by more than 50% since 1980, and now stands at 330 million visitors per year.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (121, 2, 2023, 'Text 3', 'The Internet may be changing merely what we remember, not our capacity to do so, suggests Columbia University psychology professor Betsy Sparrow. In 2011, Sparrow led a study in which participants were asked to record 40 factoids in a computer (“an ostrich’s eye is bigger than its brain,” for example). Half of the participants were told the information would be erased, while the other half were told it would be saved. Guess what? The latter group made no effort to recall the information when quizzed on it later, because they knew they could find it on their computers. In the same study, a group was asked to remember both the information and the folders it was stored in. They didn’t remember the information, but they remembered how to find the folders. In other words, human memory is not deteriorating but “adapting to new communications technology,” Sparrow says.

In a very practical way, the Internet is becoming an external hard drive for our memories, a process known as “cognitive offloading.” Traditionally, this role was fulfilled by data banks, libraries, and other humans. Your father may never remember birthdays because your mother does, for instance. Some worry that this is having a destructive effect on society, but Sparrow sees an upside. Perhaps, she suggests, the trend will change our approach to learning from a focus on individual facts and memorization to an emphasis on more conceptual thinking—something that is not available on the Internet. “I personally have never seen all that much intellectual value in memorizing things,” Sparrow says, adding that we haven’t lost our ability to do it.

Still other experts say ifs too soon to understand how the Internet affects our brains. There is no experimental evidence showing that it interferes with our ability to focus, for instance, wrote psychologists Christopher Chabris and Daniel J. Simons. And surfing the web exercised the brain more than reading did among computer-savvy older adults in a 2008 study involving 24 participants at the Semel Institute for Neuroscience and Human Behavior at the University of California, Los Angeles.

“There may be costs associated with our increased reliance on the Internet, but I’d have to imagine that overall the benefits are going to outweigh those costs,” observes psychology professor Benjamin Storm. “It seems pretty clear that memory is changing, but is it changing for the better? At this point, we don’t know.”', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (122, 2, 2023, 'Text 4', 'Teenagers are paradoxical. That’s a mild and detached way of saying something that parents often express with considerably stronger language. But the paradox is scientific as well as personal. In adolescence, helpless and dependent children who have relied on grown-ups for just about everything become independent people who can take care of themselves and help each other. At the same time, once cheerful and compliant children become rebellious teenage risk-takers.

A new study published in the journal Child Development, by Eveline Crone of the University of Leiden and colleagues, suggests that the positive and negative sides of teenagers go hand in hand. The study is part of a new wave of thinking about adolescence. For a long time, scientists and policy makers concentrated on the idea that teenagers were a problem that needed to be solved. The new work emphasizes that adolescence is a time of opportunity as well as risk.

The researchers studied “prosocial” and rebellious traits in more than 200 children and young adults, ranging from 11 to 28 years old. The participants filled out questionnaires about how often they did things that were altruistic and positive, like sacrificing their own interests to help a friend, or rebellious and negative, like getting drunk or staying out late.

Other studies have shown that rebellious behavior increases as you become a teenager and then fades away as you grow older. But the new study shows that, interestingly, the same pattern holds for prosocial behavior. Teenagers were more likely than younger children or adults to report that they did things like unselfishly helping a friend.

Most significantly, there was a positive correlation between prosociality and rebelliousness. The teenagers who were more rebellious were also more likely to help others. The good and bad sides of adolescence seem to develop together.

Is there some common factor that underlies these apparently contradictory developments? One idea is that teenage behavior is related to what researchers call “reward sensitivity.” Decision-making always involves balancing rewards and risks, benefits and costs. “Reward sensitivity” measures how much reward it takes to outweigh risk.

Teenagers are particularly sensitive to social rewards—winning the game, impressing a new friend, getting that boy to notice you. Reward sensitivity, like prosocial behavior and risk-taking, seems to go up in adolescence and then down again as we age. Somehow, when you hit 30, the chance that something exciting and new will happen at that party just doesn’t seem to outweigh the effort of getting up off the couch.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (123, 2, 2023, NULL, 'Net-Zero Rules Set to Send Cost of New Homes and Extensions Soaring

New building regulations aimed at improving energy efficiency are set to increase the price of new homes, as well as those of extensions and loft conversions on existing ones.

The rules, which came into effect on Wednesday in England, are part of government plans to reduce the UK''s carbon emissions to net zero by 2050. They set new standards for ventilation, energy efficiency and heating, and state that new residential buildings must have charging points for electric vehicles.

The moves are the most significant change to building regulations in years, and industry experts say they will inevitably lead to higher prices at a time when a shortage of materials and high labour costs are already driving up bills.

Brian Berry, chief executive of the Federation of Master Builders, says the measures will require new materials, testing methods, products and systems to be installed. “All this comes at an increased cost during a time when prices are already sky high. Inevitably, consumers will have to pay more,” he says.

Gareth Belsham, of surveyors Naismiths, says people who are upgrading, or extending their home, will be directly affected. “The biggest changes relate to heating and insulation,” he explains. “There are new rules concerning the amount of glazing used in extensions, and any new windows or doors must be highly insulated.”

Windows and doors will have to adhere to higher standards, while there are new limits on the amount of glazing you can have to reduce unwanted heat from the sun.

Thomas Goodman, of MyJobQuote, says this will bring in new restrictions for extensions. “Glazing on windows, doors and roof lights must cover no more than 25% of the floor area to prevent heat loss,” he says.

As the rules came into effect last Wednesday, property developers were rushing to file plans just before the deadline. Any plans submitted before that date are considered to be under the previous rules, and can go ahead as long as work starts before 15 June next year.

Builders which have costed projects, but have not filed the paperwork, may need to go back and submit fresh estimates, says Marcus Jefford of Build Aviator.

Materials prices are already up 25% in the last two years. How much overall prices will increase as a result of the rule changes is not clear. “Whilst admirable in their intentions, they will add to the cost of housebuilding at a time when many already feel that they are priced out of homeownership,” says Jonathan Rolande of the National Association of Property Buyers. “An average extension will probably see around £3,000 additional cost thanks to the new regs.”

John Kelly, a construction lawyer at Freeths law firm, believes prices will eventually come down. But not in the immediate future. “As the marketplace adapts to the new requirements, and the technologies that support them, the scaling up of these technologies will eventually bring costs down, but in the short term, we will all have to pay the price of the necessary transition,” he says.

However, the long-term effects of the changes will be more comfortable and energy-efficient homes, adds Andrew Mellor, of PRP architects. “Homeowners will probably recoup that cost over time in energy bill savings. It will obviously be very volatile at the moment, but they will have that benefit over time.”', 'text', NULL, '{"A": "The rise of home prices is a temporary matter.", "B": "Builders possibly need to submit new estimates of their", "C": "There will be specific limits on home extensions to prevent heat loss.", "D": "The new rules will take home prices to an even higher", "E": "Many people feel that home prices are already beyond", "F": "The new rules will affect people whose home extensions include new windows or doors.", "G": "The rule changes will benefit homeowners eventually."}'::jsonb, '{"gtype": "matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (124, 3, 2023, NULL, 'In the late 18th century, William Wordsworth became famous for his poems about nature. And he was one of the founders of a movement called Romanticism, which celebrated the wonders of the natural world.

Poetry is powerful. Its energy and rhythm can capture a reader, transport them to another world and make them see things differently. Through carefully selected words and phrases, poems can be dramatic, funny, beautiful, moving and inspiring.

No one knows for sure when poetry began but it has been around for thousands of years, even before people could write. It was a way to tell stories and pass down history. It is closely related to song and even when written it is usually created to be performed out loud. Poems really come to life when they are recited. This can also help with understanding them too, because the rhythm and sounds of the words become clearer.', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (125, 4, 2023, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (126, 4, 2023, NULL, NULL, 'text', 'en2/2023-2/2023-2-q48.jpg', NULL, '{"gtype": "writing", "images": ["assets/2023-2-q48.jpg"]}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (127, 1, 2024, NULL, 'Your social life is defined as “the activities you do with other people, for pleasure, when you are not working”. It’s important to have a social life, but what’s right for one person won’t be right for another. Some of us feel energised by spending lots of time with others, {{1}} some of us may feel drained, even if it’s doing something we enjoy.

This is why finding a {{2}} in your social life is key. Spending too much time on your own, not {{3}} others, can make you feel lonely and {{4}} . Loneliness is known to impact on your mental health and {{5}} a low mood. Anyone can feel lonely at any time. This might be especially true if, {{6}} , you are working from home and you are {{7}} on the usual social conversations that happen in an office. Other life changes can {{8}} periods of loneliness too, such as retirement, changing jobs or becoming a parent.

It’s important to recognise these feelings of loneliness. There are ways to {{9}} a social life, but it can feel overwhelming {{10}} . It’s a great idea to start by thinking about hobbies you enjoy. You can then find groups and activities related to those where you will be able to meet {{11}} people. There are groups aimed at new parents, at those who want to {{12}} a new sport for the first time, or networking events for those in the same profession to meet up and {{13}} ideas.

On the other hand, it’s {{14}} possible to have too much of a social life. If you feel like you’re always doing something and there is never any {{15}} in your calendar for downtime, you could suffer social burnout or social {{16}} . We all have our own social limit and it’s important to recognise when you’re feeling like it’s all too much. Low mood, low energy, irritability and trouble sleeping could all be {{17}} of poor social health. Make sure you {{18}} some time in your diary when you’re {{19}} for socialising and use this time to relax, {{20}} and recover.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (128, 2, 2024, 'Text 1', 'In her new book Cogs and Monsters: What Economics Is, and What It Should Be, Diane Coyle, an economist at Cambridge University, argues that the digital economy requires new ways of thinking about progress. “Whatever we mean by the economy growing, by things getting better, the gains will have to be more evenly shared than in the recent past,” she writes. “An economy of tech millionaires or billionaires and gig workers, with middle-income jobs undercut by automation, will not be politically sustainable.”

Improving living standards and increasing prosperity for more people will require greater use of digital technologies to boost productivity in various sectors, including health care and construction, says Coyle. But people can’t be expected to embrace the changes if they’re not seeing the benefits — if they’re just seeing good jobs being destroyed.

In a recent interview, Coyle said she fears that tech’s inequality problem could be a roadblock to deploying AI. “We’re talking about disruption,” she says. “These are transformative technologies that change the ways we spend our time every day, that change business models that succeed.” To make such “tremendous changes,” she adds, you need social buy-in.

Instead, says Coyle, resentment is simmering among many as the benefits are perceived to go to elites in a handful of prosperous cities.

According to the Brookings Institution, a short list of eight American cities that included San Francisco, San Jose, Boston, and Seattle had roughly 38% of all tech jobs by 2019. New AI technologies are particularly concentrated: Brookings’s Mark Muro and Sifan Liu estimate that just 15 cities account for two-thirds of the AI assets and capabilities in the United States.

The dominance of a few cities in the invention and commercialization of AI means that geographical disparities in wealth will continue to soar. Not only will this foster political and social unrest, but it could, as Coyle suggests, hold back the sorts of AI technologies needed for regional economies to grow.

Part of the solution could lie in somehow loosening the stranglehold that Big Tech has on defining the AI agenda. That will likely take increased federal funding for research independent of the tech giants.

A more immediate response is to broaden our digital imaginations to conceive of AI technologies that don’t simply replace jobs but expand opportunities in the sectors that different parts of the country care most about, like health care, education, and manufacturing.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (129, 2, 2024, 'Text 2', 'The UK is facing a future construction crisis because of a failure to plant trees to produce wood, Confor has warned. The forestry and wood trade body has called for urgent action to reduce the country’s reliance on timber imports and provide a stable supply of wood for future generations. Currently only 20 per cent of the UK’s wood requirement is home-grown while it remains the second-largest net importer of timber in the world.

Coming at a time of fresh incentives from the UK government for landowners to grow more trees, the trade body says these don’t go far enough and fail to promote the benefits of planting them to boost timber supplies. “Not only are we facing a carbon crisis now, but we will also be facing a future construction crisis because of a failure to plant trees to produce wood,” said Stuart Goodall, chief executive of Confor. “For decades we have not taken responsibility for investing in our domestic wood supply, leaving us exposed to fluctuating prices and fighting for future supplies of wood as global demand rises and our own supplies fall.”

The UK has ideal conditions for growing wood to build low-carbon homes and is a global leader in certifying that its forests are sustainably managed, Confor says. While around three quarters of Scottish homes are built from Scottish timber, the use of home-grown wood in England is only around 25 per cent. The causes of the UK’s current position are complex and range from outdated perceptions of productive forestry to the decimation of trees by grey squirrels. It also encompasses significant hesitation on behalf of farmers and other landowners to invest in longer-term planting projects.

While productive tree planting can deliver real financial benefits to rural economies and contribute to the UK’s net-zero strategy, the focus of government support continues to be on food production and the rewilding and planting of native woodland solely for biodiversity. Goodall added: “While food production and biodiversity health are clearly of critical importance, we need our land to also provide secure supplies of wood for construction, manufacturing and contribute to net zero.”

“While the UK government has stated its ambition for more tree planting, there has been little action on the ground. Confor is now calling for much greater impetus behind those aspirations to ensure we have enough wood to meet increasing demand.”', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (130, 2, 2024, 'Text 3', 'One of the biggest challenges in keeping unsafe aging drivers off the road is convincing them that it’s time to turn over the keys. “It’s a complete life-changer” when someone stops—or is forced to stop—driving, said former risk manager Anne M. Menke.

“The American Medical Association advises physicians that ‘in situations where clear evidence of substantial driving impairment implies a strong threat to patient and public safety, and where the physician’s advice to discontinue driving privileges is ignored, it is desirable and ethical to notify the Department of Motor Vehicles,’” Menke wrote. “Some states require physicians to report, others allow but do not mandate reports, while a few consider a report a breach of confidentiality. There could be liability and penalties if a physician does not act in accordance with state laws on reporting and confidentiality,” she counseled.

Part of the problem in keeping older drivers safe is that the difficulties are addressed piecemeal by different professions with different focuses, including gerontologists, highway administration officials, automotive engineers and others, said gerontologist Elizabeth Dugan. “There’s not a National Institute of Older Driver Studies,” she said. “We need better evidence on what makes drivers unsafe” and what can help, said Dugan.

One thing that does seem to work is requiring drivers to report in person for license renewal. Mandatory in-person renewal was associated with a 31 per cent reduction in fatal crashes involving drivers 85 or older, according to one study. Passing vision tests also produced a similar decline in fatal crashes for those drivers, although there appeared to be no benefit from combining the two.

Many older drivers don’t see eye doctors or can’t afford to. Primary care providers have their hands full and may not be able to follow through with patients who have trouble driving because they can’t turn their heads or remember where they are going—or have gotten shorter and haven’t changed their seat settings sufficiently to reach car pedals easily.

As long as there are other cars on the roads, self-driving cars won’t solve the problems of crashes, said Dugan. Avoiding dangers posed by all those human drivers would require too many algorithms, she said. But we need to do more to improve safety, said Dugan. “If we’re going to have 100-year lives, we need cars that a 90-year-old can drive comfortably.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (131, 2, 2024, 'Text 4', 'If you look at the apps on your phone, chances are you have at least one related to your health—and probably several. Whether it is a mental health app, a fitness tracker, a connected health device or something else, many of us are taking advantage of this technology to keep better track of our health in some shape or form. Recent research from the Organization for the Review of Care and Health Applications found that 350,000 health apps were available on the market, 90,000 of which launched in 2020 alone.

While these apps have a great deal to offer, it is not always clear how the personal information we input is collected, safeguarded and shared online. Existing health privacy law, such as the Health Insurance Portability and Accountability Act, is primarily focused on the way hospitals, doctors’ offices, clinics and insurance companies store health records online. The health information these apps and health data tracking wearables are collecting typically does not receive the same legal protections.

Without additional protections in place, companies may share (and potentially monetize) personal health information in a way consumers may not have authorized or anticipated. In 2021, Flo Health faced a Federal Trade Commission (FTC) investigation. The FTC alleged in a complaint that “despite express privacy claims, the company took control of users’ sensitive fertility data and shared it with third parties.” Flo Health and the FTC settled the matter with a Consent Order requiring the company to get app users’ express affirmative consent before sharing their health information as well as to instruct the third parties to delete the data they had obtained.

Section 5 of the FTC Act empowers the FTC to initiate enforcement action against unfair or deceptive acts, meaning the FTC can only act after the fact if a company’s privacy practices are misleading or cause unjustified consumer harm. While the FTC is doing what it can to ensure apps are keeping their promises to consumers around the handling of their sensitive health information, the rate at which these health apps are hitting the market demonstrates just how immense of a challenge this is.

As to the prospects for federal legislation, commentators suggest that comprehensive federal privacy legislation seems unlikely in the short term. States have begun implementing their own solutions to shore up protections for consumer-generated health data. California has been at the forefront of state privacy efforts with the California Consumer Privacy Act of 2018. Virginia, Colorado and Utah have also recently passed state consumer data privacy legislation.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (132, 2, 2024, 'How Colleges Weigh Applicants’ Extracurricular Activities', 'High school students eager to stand out in the college application process often participate in a litany of extracurricular activities hoping to bolster their chances of admission to a selective undergraduate institution.

However, college admissions experts say that the quality of a college hopeful’s extracurricular activities matters more than the number of activities he or she participates in.

Sue Rexford, the director of college guidance at the Charles E. Smith Jewish Day School, says it is not necessary for a student filling out the Common Application to list 10 activities in the application.

“No college will expect that a student has a huge laundry list of extracurriculars that they have been passionately involved in each for an extended period of time,” Rexford wrote in an email.

Experts say it is tougher to distinguish oneself in a school-affiliated extracurricular activity that is common among high school students than it is to stand out while doing an uncommon activity.

“The competition to stand out and make an impact is going to be much stiffer, and so if they’re going to do a popular activity, I’d say, be the best at it,” says Sara Harberson, a college admissions consultant.

High school students who have an impressive personal project they are working on independently often impress colleges, experts say.

“For example, a student with an interest in entrepreneurship could demonstrate skill and potential by starting a profitable small business,” Olivia Valdes, the founder of Zen Admissions consulting firm, wrote in an email.

Joseph Adegboyega-Edun, a Maryland high school guidance counselor, says unconventional extracurricular activities can help students impress college admissions offices, assuming they demonstrated serious commitment. “Again, since one of the big questions high school seniors must consider is ‘What makes you unique?,’ having an uncommon extracurricular activity vs. a conventional one is an advantage,” he wrote in an email.

Experts say demonstrating talent in at least one extracurricular activity can help in the college admissions process, especially at top-tier undergraduate institutions.

“Distinguishing yourself in one focused type of extracurricular activity can be a positive in the admissions process, especially for highly selective institutions, where having top grades and test scores is not enough,” Katie Kelley, admissions counselor at IvyWise admissions consultancy, wrote in an email. “Students need to have that quality or hook that will appeal to admissions officers and allow them to visualize how the student might come and enrich their campus community.”

Extracurricular activities related to the college major declared on a college application are beneficial, experts suggest. “If you already know your major, having an extracurricular that fits into that major can be a big plus,” says Mayghin Levine, the manager of educational opportunities with The Cabbage Patch Settlement House, a Louisville, Kentucky, nonprofit community center.

High school students who have had a strong positive influence on their community through an extracurricular activity may impress a college and win a scholarship, says Erica Gwyn, a former math and science magnet program assistant at a public high school who is now executive director of the Kaleidoscope Careers Academy in Atlanta, a nonprofit organization.', 'text', NULL, '{"A": "Students who stand out in a specific extracurricular activity will be favored by top-tier institutions.", "B": "Students whose extracurricular activity has benefited their community are likely to win a scholarship.", "C": "Undertaking too many extracurricular activities will hardly be seen as a plus by colleges.", "D": "A student who exhibits abilities in doing business can impress colleges.", "E": "High school students participating in a popular activity should excel in it.", "F": "Engaging in uncommon activities can demonstrate students’ determination and dedication.", "G": "It is advisable for students to choose an extracurricular activity that is related to their future study at college."}'::jsonb, '{"gtype": "matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (133, 3, 2024, NULL, 'With the smell of coffee and fresh bread floating in the air, stalls bursting with colourful vegetables and tempting cheeses, and the buzz of friendly chats, farmers’ markets are a feast for the senses. They also provide an opportunity to talk to the people responsible for growing or raising your food, support your local economy and pick up fresh seasonal produce—all at the same time.

Farmers’ markets are usually weekly or monthly events, most often with outdoor stalls, which allow farmers or producers to sell their food directly to customers. The size or regularity of markets can vary from season to season, depending on the area’s agricultural calendar, and you’re likely to find different produce on sale at different times of the year. By cutting out the middleman, the farmers secure more profit for their produce. Shoppers also benefit from seeing exactly where—and to who—their money is going.', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (134, 4, 2024, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (135, 4, 2024, NULL, NULL, 'text', 'en2/2024-2/2024-2-q48.jpg', NULL, '{"gtype": "writing", "images": ["assets/2024-2-q48.jpg"]}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (136, 1, 2025, NULL, 'There are many understandable reasons why you might find it difficult to ask for help when you need it. Psychologists have been interested in this {{1}} for decades, not least because people’s widespread {{2}} to ask for help has led to some high-profile failures.

Asking for help takes {{3}} . It involves communicating a need on your part — there’s something you can’t do. {{4}} , you’re broadcasting your own weakness, which can be {{5}} . You might have {{6}} about losing control of whatever it is you are asking for help with. {{7}} someone starts to help, perhaps they will take over, or get a credit for your early efforts. Yet another {{8}} that you might be worried about is being a nuisance or {{9}} the person you go to for help.

If you struggle with low self-esteem, you might find it especially difficult to {{10}} for help because you have the added worry of the other person {{11}} your request. You might see such refusals as implying something {{12}} about the status of your relationship with them. To {{13}} these difficulties, try to remind yourself that everyone needs help sometimes. Nobody knows everything and can do everything all by themselves. And while you might {{14}} coming across as incompetent, there’s actually research that shows that advice-seekers are {{15}} as more competent, not less.

Perhaps most encouraging of all is a paper from 2022 by researchers at Stanford University, in California, that involved a mix of contrived help-seeking interactions and asking people to {{16}} times they’d sought help in the past. The findings showed that help-seekers generally underestimate how {{17}} other people will be to help and how good it will make the help-giver feel (for most people, having the chance to help someone is highly {{18}} ).

So bear all this in mind the next time you need to ask for help. {{19}} , take care over who you ask and when you ask them. And if someone can’t help right now, avoid taking it personally. They might just be too {{20}} , or they might not feel confident about their ability to help.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (137, 2, 2025, 'Text 1', 'U.S. customers historically tipped people they assumed were earning most of their income via tips, such as restaurant servers earning less than the minimum wage. In the early 2010s, a wide range of businesses started processing purchases with iPads and other digital payment systems. These systems often prompted customers to tip for services that were not previously tipped.

Today’s tip requests are often not connected to the salary and service norms that used to determine when and how people tip. Customers in the past nearly always paid tips after receiving a service, such as at the conclusion of a restaurant meal, after getting a haircut or once a pizza was delivered. That timing could reward high-quality service and give workers an incentive to provide it.

It’s becoming more common for tips to be requested beforehand. And new tipping technology may even automatically add tips.

The prevalence of digital payment devices has made it easier to ask customers for a tip. That helps explain why tip requests are creeping into new kinds of services. Customers now routinely see menus of suggested default options — often well above 20% of what they owe. The amounts have risen from 10% or less in the 1950s to 15% around the year 2000 to 20% or higher today. This increase is sometimes called tipflation — the expectation of ever-higher tip amounts.

Tipping has always been a vital source of income for workers in historically tipped services, like restaurants, where the tipped minimum wage can be as low as US $2.13 an hour. Tip creep and tipflation are now further supplementing the income of many low-wage service workers.

Notably, tipping primarily benefits some of these workers, such as waiters, but not others, such as cooks and dishwashers. To ensure that all employees were paid fair wages, some restaurants banned tipping and increased prices, but this movement towards no-tipping services has largely fizzled out.

So to increase employee wages without raising prices, more employers are succumbing to temptations of tip creep and tipflation. However, many customers are frustrated because they feel they are being asked for too high of a tip too often. And, as our research emphasizes, tipping now seems to be more coercive, less generous, and often completely dissociated from service quality.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (138, 2, 2025, 'Text 2', 'When it was established, the National Health Service (NHS) was visionary: offering high-quality, timely care to meet the dominant needs of the population it served. Nearly 75 years on, with the UK facing very different health challenges, it is clear that the model is out of date.

From life expectancy to cancer and infant mortality rates, we are lagging behind many of our peers. With more than 6.8 million on waitlists, healthcare is becoming increasingly inaccessible for those who cannot opt to pay for private treatment; and the cost of providing healthcare is increasingly squeezing our investment in other public services. As demand for healthcare continues to grow, pressures on the workforce — which is already near breaking point — will only become more acute.

Many of the answers to the crisis in health and care are well rehearsed. We need to be much better at reducing and diverting demand on health services, rather than simply managing it. Much more needs to be invested in communities and primary care to reduce our reliance on hospitals. And capacity in social care needs to be greater, to support the growing number of people living with long-term conditions.

Yet despite two decades of strategies and a number of major health reforms, we have failed to make meaningful progress on any of these aims. That is why the Reform think tank is launching a new programme of work entitled “Reimagining health”, supported by ten former health ministers. Together, we are calling for a much more open and honest conversation about the future of health in the UK, and an “urgent rethink” of the hospital-centric model we retain.

This must begin with the question of how we maximise the health of the nation, rather than “fix” the NHS. It is estimated, for example, that healthcare accounts for only about 20% of health outcomes. Much more important are the places we live, work and socialise — yet there is no clear cross-government strategy for improving these social determinants of health. Worse, when policies like the national obesity strategy are scrapped, taxpayers are left with the hefty price tag of treating the illnesses, like diabetes, that result.

Reform wants to ask how power and resources should be distributed in our health system. What health functions should remain at the centre, and what should be given to local leaders, often responsible for services that create health, and with a much better understanding of the needs of their populations?', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (139, 2, 2025, 'Text 3', 'Heat action plans, or HAPs, have been proliferating in India in the past few years. In general, an HAP spells out when and how officials should issue heat warnings and alert hospitals and other institutions. Nagpur’s plan, for instance, calls for hospitals to set aside “cold wards” in the summer for treating heatstroke patients, and advises builders to give construction laborers a break from work on very hot days.

But implementation of existing HAPs has been uneven, according to a report from the center for Policy Research. Many lack adequate funding, it found. And their triggering thresholds often are not customized to the local climate. In some areas, high daytime temperatures alone might serve as an adequate trigger for alerts. But in other places, nighttime temperatures or humidity might be as important a gauge of risk as daytime highs.

Mumbai’s April heat stroke deaths highlighted the need for more nuanced and localized warnings, researchers say. That day’s high temperature of roughly 36°C was 1°C shy of the heat wave alert threshold for coastal cities set by national meteorological authorities. But the effects of the heat were amplified by humidity — an often neglected factor in heat alert systems — and the lack of shade at the late-morning outdoor ceremony.

To help improve HAPs, urban planner Kotharkar’s team is working on a model plan that outlines best practices and could be adapted to local conditions. Among other things, she says, all cities should create a vulnerability map to help focus responses on the populations most at risk.

Such mapping doesn’t need to be complex, Kotharkar says. “A useful map can be created by looking at even a few key parameters.” For example, neighborhoods with a large elderly population or informal dwellings that cope poorly with heat could get special warnings or be bolstered with cooling centers. The Nagpur project has already created a risk and vulnerability map, which enabled Kotharkar to tell officials which neighborhoods to focus on in the event of a heat wave this summer.

HAPs shouldn’t just include short-term emergency responses, researchers say, but also recommend medium- to long-term measures that could make communities cooler. In Nagpur, for example, Kotharkar’s team has been able to advise city officials about where to plant trees to provide shade. HAPs could also guide efforts to retrofit homes or modify building regulations. “Reducing deaths in an emergency is a good target to have, but it’s the lowest target,” says Climate researcher Chandni Singh.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (140, 2, 2025, 'Text 4', 'Navigating beyond the organised pavements and parks of our urban spaces, desire paths are the unofficial footprints of a community, revealing the unspoken preferences, shared shortcuts and collective choices of humans. Often appearing as trodden dirt tracks through otherwise neat green spaces, these routes of collective disobedience cut corners, bisect lawns and cross hills, representing the natural capability of people (and animals) to go from point A to point B most effectively.

Urban planners interpret desire paths as more than just convenient shortcuts; they offer valuable insights into the dynamics between planning and behaviour. Ohio State University allowed its students to navigate the Oval, a lawn in the centre of campus, freely, then proceeded to pave the desire paths, creating a web of effective routes students had established.

Yet, reluctance persists among other planners to integrate desire paths into formal plans, citing concerns about safety, environmental impact, or primarily, aesthetics. A Reddit webpage devoted to the phenomenon, boasting nearly 50,000 members, showcases images of local desire paths adorned with signs instructing pedestrians to adhere to designated walkways, underscoring the rebellious nature inherent in these human-made tracks. This clash highlights an ongoing struggle between the organic, user-driven evolution of public spaces and the desire for a visually curated and controlled urban environment.

The Wickquasgeck Trail is an example of a historical desire path, created by Native Americans to cross the forests of Manhattan and move between settlements quickly. This trail, when Dutch colonists arrived, was widened and made into one of the main trade roads across the island, known at the time as de Heere Straat, or Gentlemen’s Street. Following the British assumption of control in New York, the street was renamed Broadway. Notably, Broadway stands out as one of the few areas in NYC that defies the grid-based system applied to the rest of the city, cutting a diagonal across parts of the city.

In online spaces, desire paths have sparked a fascination that can approach obsession, with the Reddit page serving as a hub. Contributors offer a wide array of stories, from little-known new shortcuts to long-established alternate routes.

Animal desire paths, such as ducks forging trails through frozen ponds or dogs carving direct routes in gardens, highlight the adaptability of these trails in both human and animal experiences. As desire paths criss-cross through both physical and virtual landscapes, they stand as a proof of the collective insistence on forging unconventional routes and embracing the spirit of communal choice.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (141, 2, 2025, NULL, 'Five Steps to Suggesting a Change at Work That’ll Actually Get Taken Seriously

Everyone wants to be that person — the one who looks at the same information as everyone else, but who sees a fresh, innovative solution. However, it takes more than simply having a good idea. How you share it is as important as the suggestion itself.

Why? Because writing a new script — literally or figuratively — means that other team members will have to adapt to something new. So whether you’re suggesting a (seemingly) benign change like streamlining outdated protocol, or a bigger change like adding an hour to each workday so people can leave early on Fridays, you’re asking others to reimagine their workflow or schedule. Not to mention, if the process you’re scrapping is one someone else suggested, there’s the possibility of hurt feelings.

To gain buy-in on an innovative, new idea, follow these steps:

{{41}}

Great ideas don’t stand alone. In other words, you can’t mention your suggestion once and expect it to be adopted. To see a change, you’ll need to champion your plan and sell its merits. In addition, you need to be willing to stand up to scrutiny and criticism and be prepared to explain your innovation in different ways for various audiences.

{{42}}

Sometimes it makes sense to go to your boss first. But other times, it’s useful to build a coalition among your co-workers or other stakeholders. When it works, it works great — because you’re ready for your stubborn supervisor’s pushback with answers like, “Actually, I connected with a few people in our tech department to discuss how much time these kinds of website updates would take, and they suggested they have the bandwidth.”

{{43}}

One of the biggest barriers to gaining buy-in occurs when the owner of an idea is viewed as argumentative, defensive, or close-minded. Because, let’s be honest: No one likes a know-it-all. So, if people disagree with you, don’t be indignant. Instead, listen to their concerns fully, try to understand their perspective, and include their concerns (and possible remedies) in future discussions.

So, instead of saying, “Martha, our current slogan is confusing and should be updated,” you could try, “Martha raises a great point that our current slogan has a long history for our stakeholders, but I wonder if we might be able to brainstorm a tagline that could build on that — and be clearer for new customers.”

{{44}}

New ideas are the grandchildren of old ones. In other words, don’t throw old solutions under the bus to make your improvement stand out. Remember that in light of whatever the problem the old system solved — or, maybe, has failed to solve in recent memory — it was a great idea at the time. Appreciating the older contributions as you suggest future innovations helps bolster the credibility of your idea.

{{45}}

When pitching a new idea, it’s important to use the language of abundance instead of the language of deficit. Instead of saying what is wrong, broken, or suboptimal, talk about what is right, fixable, or ideal. For example, try, “I can see lots of applications for this new approach” rather than, “This innovation is the only way.” Be optimistic but realistic, and you will stand out.', 'text', NULL, '{"A": "Stay positive", "B": "Respect the past", "C": "Use channels", "D": "Give it time", "E": "Invite resistance", "F": "Be a salesman", "G": "Be humble"}'::jsonb, '{"gtype": "heading_matching", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (142, 3, 2025, NULL, 'You know the moment — the conversation slows, then there’s a pause. It’s awkward, and so awkward that some people will panic and say anything. Do we all find such silences so stressful?

Researchers analysed the frequency and impact of gaps greater than 2 seconds during conversations, including an overview of previous studies which indicate that the fear of awkward silences can be so extreme that people avoid talking to strangers, even though doing so is likely to be an enjoyable experience.

During conversations with short gaps, people feel more connected to their conversation partners. But such feelings of connection markedly dip when entering a long gap. Long gaps between strangers are likely to be followed by a change in topic.

But the opposite seems to be true for conversations between friends. Long gaps there saw increased connection. Between friends, longer gaps seem to provide natural moments for reflection and expression.', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (143, 4, 2025, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (144, 4, 2025, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-06T04:24:56.802922+00:00', '2026-11-06T04:24:56.802922+00:00'),
  (347, 6, 2009, '第 36～37 题题干', '张教授：在南美洲发现的史前木质工具存在于 13000 年以前。有的考古学家认为，这些工具是其祖先，从西伯利亚迁徙到阿拉斯加的人群使用的。这一观点难以成立，因为要到达南美洲，这些人群必须在 13000 年前经历长途跋涉，而在从阿拉斯加到南美洲之间，从未发现 13000 年前的木质工具。

李研究员：您恐怕忽视了，这些木质工具是在泥煤沼泽中发现的，北美很少有泥煤沼泽。木质工具在普通的泥土中几年内就会腐烂化解。
![2009年36~37题共享题干原卷切片](images/2009_shared_36_37.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [36, 37]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (348, 6, 2009, '第 40～41 题题干', '因为照片的影像是通过光线与胶片的接触形成的，所以每张照片都具有一定的真实性。但是，从不同角度拍摄的照片总是反映了物体某个侧面的真实，而不是全部的真实。在这个意义上，照片又是不真实的。因此，在目前的技术条件下，以照片作为证据是不恰当的，特别是在法庭上。
![2009年40~41题共享题干原卷切片](images/2009_shared_40_41.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [40, 41]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (349, 7, 2009, '论证有效性分析 (30 分)', '1000 是 100 的十倍，但是当分母大到上百亿的时候，作为分子的这两个数的差别就失去了意义。在知识经济时代，任何人所掌握的知识，都只是沧海一粟，这使得在培养与选拔人才时，知识尺度已变得毫无意义。

现代网络技术可以使你在最短的时间内查询到你所需要的任何知识信息，有的大学毕业生因此感叹何必要为学习各种知识数年寒窗，这不无道理。传授知识不应当继续成为教育，特别是高等教育的功能。学习知识需要记忆。记忆能力，是浅层次的大脑功能。人们在思维方面的差异，不在于能记住什么，而在于能提出什么。素质教育的真正目标，是培养批判性思维与创造性思维能力。知识与此种能力之间并没有实质性的联系，否则就难以解释，具备与爱因斯坦相同知识背景的人多的是，为什么唯独他发现了相对论。硕士、博士这些知识头衔的实际价值一再受到有识之士的质疑，道理就在这里。

“知识就是力量”这一曾经激励了几代人的口号，正在成为空洞的历史回声，这其实是时代的进步。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (350, 7, 2009, '论说文 (35 分)', NULL, 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (351, 7, 2010, '论证有效性分析 (30 分)', '美国学者弗里德曼的《世界是平的》一书认为，全球化对当代人类社会的思想、经济、政治和文化等领域产生了深刻影响。全球化抹去了各国的疆界，使世界从立体变成了平面，也就是说，世界各国之间的社会发展差距正在日益缩小。

“世界是平的”的观点，是基于近几十年信息传播技术迅速发展的状况而提出的。互联网的普及、软件的创新使海量信息迅速扩散到世界各地。由于世界是平的，穷国可以和富国一样在同一平台上接收同样的最新信息，这样就大大促进了各国的经济发展，从而改善了它们的国际地位。

事实也是如此。所谓“金砖四国”国际声望的上升，无不得益于它们的经济成就，无不得益于互联网技术的发展。同时也可作为“世界是平的”这一观点的有力佐证。

毋庸置疑，信息传播技术革命还远未结束，互联网技术将会有更大的发展，人类社会将会有更惊人的变化。可以预言，由于信息技术的迅猛发展，世界的经济格局与政治格局将会发生巨大的变化，世界最不发达国家和最发达国家之间再也不会让人有天壤之别的感觉，非洲大陆将会变成另一个北美。同样也可以预言，由于中国的信息技术发展迅猛，中国和世界一样，也会从立体变为平面，中国东西部之间的经济鸿沟将被填平，中国西部的雄起指日可待。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (352, 7, 2010, '论说文 (35 分)', '一个真正的学者，其崇高使命是追求真理。学者个人的名利乃至生命与之相比都微不足道，但因为其献身于真理就会变得无限伟大。一些著名大学的校训中都含有追求真理的内容。然而，近年学术界的一些状况与追求真理这一使命相去甚远，部分学者的功利化倾向越来越严重，抄袭剽窃、学术造假、自我炒作、沽名钓誉等现象时有所闻。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (353, 6, 2011, '第 49～50 题题干', '某家长认为，有想象力才能进行创造性劳动，但想象力和知识是天敌。人在获得知识的过程中，想象力会消失。因为知识符合逻辑，而想象力无章可循。换句话说，知识的本质是科学，想象力的特征是荒诞。人的大脑一山不容二虎：学龄前，想象力独占鳌头，脑子被想象力占据；上学后，大多数人的想象力被知识驱逐出境，他们成为知识的附庸，但丧失了想象力，终身只能重复前人的发现。
![2011年49~50题共享题干原卷切片](images/2011_shared_49_50.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [49, 50]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (354, 7, 2011, '论证有效性分析 (30 分)', '如果你要从股市中赚钱，就必须低价买进股票，高价卖出股票，这是人人都明白的基本道理。但是，问题的关键在于如何判断股价的高低。只有正确地判断股价的高低，上述的基本道理才有意义，否则，就毫无实用价值。

股价的高低是一个相对的概念，只有通过比较才能显现。一般来说，要正确判断某一股票的价格高低，唯一的途径就是看它的历史表现。但是，有人在判断当前某一股价的高低时，不注重股票的历史表现，而只注重股票今后的走势，这是一种危险的行为。因为股票的历史表现是一种客观事实，客观事实具有无可争辩的确定性；股票的今后走势只是一种主观预测，主观预测具有极大的不确定性，我们怎么可以只凭主观预测而不顾客观事实呢？

再说，股价的未来走势充满各种变数，它的涨和跌不是必然的，而是或然的。我们只能借助概率进行预测。假如宏观经济、市场态势和个股表现均好，它的上涨概率就大；假如宏观经济、市场态势和个股表现均不好，它的上涨概率就小；假如宏观经济、市场态势和个股表现不一致，它的上涨概率就需要酌情而定。

由此可见，要从股市中获取利益，第一是要掌握股价涨跌的概率，第二还是要掌握股价涨跌的概率，第三也还是要掌握股价涨跌的概率。掌握了股价涨跌的概率，你就能赚钱；否则，你就会赔钱。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (355, 7, 2011, '论说文 (35 分)', '众所周知，人才是立国、富国、强国之本，如何使人才尽快地脱颖而出，是一个亟待解决的问题。人才的出现有多种途径，其中有“拔尖”，有“冒尖”。“拔尖”是指被提拔而成为尖子，“冒尖”是指通过奋斗、取得成就而得到社会的公认。有人认为我国当今某些领域的管理人才，“拔尖”的多而“冒尖”的少。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (356, 6, 2012, '第 53～55 题题干', '东宁大学公开招聘 3 个教师职位，哲学学院、管理学院和经济学院各一个，每个职位都有分别来自南山大学、西京大学、北清大学的候选人，有位“聪明”人士李先生对招聘结果做出了如下预测：
如果哲学学院录用北清大学的候选人，那么管理学院录用西京大学的候选人；
如果管理学院录用南山大学的候选人，那么哲学学院也录用南山大学的候选人；
如果经济学院录用北清大学或者西京大学的候选人，那么管理学院录用北清大学的候选人。
![2012年53~55题共享题干原卷切片](images/2012_shared_53_55.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [53, 55]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (357, 7, 2012, '论证有效性分析 (30 分)', '地球的气候变化已经成为当代世界的热点，这一问题看似复杂，其实简单，只要我们运用科学原理——如爱因斯坦的相对论——去对待，也许就会找到解决这一问题的方法。

众所周知，爱因斯坦提出的相对论颠覆了人类关于宇宙和自然的常识性观念，不管是狭义相对论还是广义相对论，都揭示了宇宙间事物运动中普遍存在的相对性。既然宇宙万物的运动都是相对的，那么我们观察问题时也应该采用相对的方法，如变换视角等。

假如我们变换视角去看一些问题，也许会得出和一般常识完全不同的观点。例如，我们称为灾害的那些自然现象，包括海啸、台风、暴雨，等等，其实也是大自然本身的一般现象而已，从大自然的视角来看，无所谓灾害不灾害，只是当它损害了人类利益、危及了人类生存的时候，从人类的视角来看，我们才称之为灾害。

再变换一下视角，从一个更广泛的范围来看，我们人类自己也是大自然的一部分。既然我们的祖先是类人猿，而类人猿正像大熊猫、华南虎、藏羚羊、扬子鳄乃至银杏、水杉等一样，是整个自然生态中的有机组成部分，那为什么我们自己就不是了呢？

由此可见，人类的问题就是大自然的问题，即使人类在某一时间部分地改变了气候，也还是整个大自然系统中的一个自然问题，自然问题自然会解决，人类不必过多干预。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (358, 7, 2012, '论说文 (35 分)', '中国现代著名哲学家熊十力先生在《十力语要》（卷一）中说：“吾国学人，总好追逐风气，一时之所尚，则群起而趋其途，如海上逐臭之夫，莫名所以。曾无一刹那，风气或变，而逐臭者复如故，此等逐臭之习，有两大病：一、各人无牢固与永久不改之业，遇事无从深入，徒养成浮动性。二、大家共趋于世所矜尚之一途，到其余千途万途，一切废弃，无人过问。此二大病，都是中国学人死症。”', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (359, 6, 2013, '第 31～32 题题干', '互联网好比一个复杂多样的虚拟世界，每台联网主机上的信息又构成一个微观虚拟世界。若在某主机上可以访问本主机的信息，则称该主机相通于自身；若主机 $x$ 能通过互联网访问主机 $y$ 的信息，则称 $x$ 相通于 $y$。已知代号分别为甲、乙、丙、丁的四台互联网主机有如下信息：
（1） 甲主机相通于任一不相通于丙的主机。
（2） 丁主机不相通于丙。
(3) 丙主机相通于任一相通于甲的主机。
![2013年31~32题共享题干原卷切片](images/2013_shared_31_32.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [31, 32]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (360, 6, 2013, '第 35～36 题题干', '年初，为激励员工努力工作，某公司决定根据每月的工作绩效评选“月度之星”。王某在当年前 10 个月恰好只在连续的 4 个月中当选“月度之星”，他的另外三个同事郑某、吴某、周某也做到了这一点。关于这四人当选“月度之星”的月份，已知：
（1） 王某和郑某仅有三个月同时当选。
（2） 郑某和吴某仅有三个月同时当选。
(3) 王某和周某不曾在同一个月当选。
(4) 仅有 2 人在 7 月同时当选。
(5) 至少有 1 人在 1 月当选。
![2013年35~36题共享题干原卷切片](images/2013_shared_35_36.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [35, 36]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (361, 6, 2013, '第 54～55 题题干', '晨曦公园拟在园内东、南、西、北四个区域种植四种不同的特色树木，每个区域只种植一种。选定的特色树种为：水杉、银杏、乌柏和龙柏。布局的基本要求是：
（1） 如果在东区或者南区种植银杏，那么在北区不能种植龙柏或乌柏。
（2） 北区或东区要种植水杉或者银杏之一。
![2013年54~55题共享题干原卷切片](images/2013_shared_54_55.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [54, 55]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (362, 7, 2013, '论证有效性分析 (30 分)', '一个国家的文化在国际上的影响力是该国软实力的重要组成部分。由于软实力是评判一个国家国际地位的要素之一，所以如何增强软实力就成了各国政府高度关注的重大问题。

其实，这一问题不难解决。既然一个国家的文化在国际上的影响力是该国软实力的重要组成部分，那么，要增强软实力，只需搞好本国的文化建设并向世人展示就可以了。

文化有两个特性，一个是普同性，一个是特异性。所谓普同性，是指不同背景的文化具有相似的伦理道德和价值观念，如东方文化和西方文化都肯定善行，否定恶行；所谓特异性，是指不同背景的文化具有不同的思想意识和行为方式，如西方文化崇尚个人价值，东方文化固守集体意识。正因为文化具有普同性，所以一国文化就一定会被他国所接受；正因为文化具有特异性，所以一国文化就一定会被他国所关注。无论是接受还是关注，都体现了该国文化影响力的扩大，也即表明了该国软实力的增强。

文艺作品当然也具有文化的本质属性。一篇小说、一出歌剧、一部电影，等等，虽然一般以故事情节、人物形象、语言特色等艺术要素取胜，但在这些作品中，也往往肯定了一种生活方式，宣扬了一种价值观念。这种生活方式和价值观念不管是普同的还是特异的，都会被他国所接受或关注，都能产生文化影响力。由此可见，只要创作更多的具有本国文化特色的文艺作品，那么文化影响力的扩大就是毫无疑义的，而国家的软实力也必将同步增强。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (363, 7, 2013, '论说文 (35 分)', '20 世纪中叶，美国的波音和麦道两家公司几乎垄断了世界民用飞机的市场，欧洲的飞机制造商深感忧虑。虽然欧洲各国之间的竞争也相当激烈，但还是采取了合作的途径，法国、德国、英国和西班牙等决定共同研制大型宽体飞机，于是“空中客车”便应运而生。面对新的市场竞争态势，波音公司和麦道公司于 1997 年一致决定组成新的波音公司，以抗衡来自欧洲的挑战。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (364, 6, 2014, '第 37～38 题题干', '某公司年度审计期间，审计人员发现一张发票，上面有赵义、钱仁礼、孙智、李信 4 个签名，签名者的身份各不相同，是经办人、复核、出纳或审批领导之中的一个，且每个签名都是本人所签。询问四位相关人员，得到以下答案：
赵义：“审批领导的签名不是钱仁礼。”
钱仁礼：“复核的签名不是李信。”
孙智：“出纳的签名不是赵义。”
李信：“复核的签名不是钱仁礼。”
已知上述每个回答中，如果提到的人是经办人，则该回答为假；如果提到的人不是经办人，则为真。
![2014年37~38题共享题干原卷切片](images/2014_shared_37_38.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [37, 38]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (365, 6, 2014, '第 53～55 题题干', '孔智、孟睿、荀慧、庄聪、墨灵、韩敏等 6 人组成一个代表队参加某次棋类大赛，其中两人参加围棋比赛，两人参加中国象棋比赛，还有两人参加国际象棋比赛。有关他们具体参加比赛项目的情况还需满足以下条件：
（1） 每位选手只能参加一个比赛项目。
（2） 孔智参加围棋比赛，当且仅当，庄聪和孟睿都参加中国象棋比赛。
(3) 如果韩敏不参加国际象棋比赛，那么墨灵参加中国象棋比赛。
(4) 如果荀慧参加中国象棋比赛，那么庄聪不参加中国象棋比赛。
(5) 荀慧和墨灵至少有一人不参加中国象棋比赛。
![2014年53~55题共享题干原卷切片](images/2014_shared_53_55.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [53, 55]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (366, 7, 2014, '论证有效性分析 (30 分)', '现代企业管理制度的设计所要遵循的重要原则是权力的制衡与监督。只要有了制衡与监督，企业的成功就有了保证。

所谓制衡，指对企业的管理权进行分解，然后使被分解的权力相互制约以达到平衡，它可以使任何人不能滥用权力；至于监督，指对企业管理进行严密观察，使企业运营处于可控范围之内。既然任何人都不能滥用权力，而且所有环节都在可控范围之内，那么企业的运营就不可能产生失误。

同时，以制衡与监督为原则所设计的企业管理制度还有一个固有特点，即能保证其实施的有效性，因为环环相扣的监督机制能确保企业内部各级管理者无法敷衍塞责。万一有人敷衍塞责，也会受到这一机制的制约而得到纠正。

再者，由于制衡原则的核心是权力的平衡，而企业管理的权力又是企业运营的动力与起点，因此，权力的平衡就可以使整个企业运营保持平衡。

另外，从本质上来说，权力平衡就是权力平等，因此，这一制度本身蕴含着平等观念。平等观念一旦成为企业的管理理念，必将促进企业内部的和谐与稳定。

由此可见，如果权力的制衡与监督这一管理原则付诸实践，就可以使企业的运营避免失误，确保其管理制度的有效性、日常运营的平衡以及内部的和谐与稳定，这样的企业一定能够成功。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (367, 7, 2014, '论说文 (35 分)', '生物学家发现，雌孔雀往往选择尾巴大而艳丽的雄孔雀作为配偶，因为雄孔雀尾巴越大越艳丽，表明它越有生命活力，其后代的健康越能得到保证。但是，这种选择也产生了问题：孔雀尾巴越大越艳丽，就越容易被天敌发现和猎获，其生存反而会受到威胁。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (368, 6, 2015, '第 31～32 题题干', '某次讨论会共有 18 名参会者。已知：
（1） 至少有 5 名青年教师是女性。
（2） 至少有 6 名女教师已过中年。
(3) 至少有 7 名女青年是教师。
![2015年31~32题共享题干原卷切片](images/2015_shared_31_32.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [31, 32]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (369, 6, 2015, '第 38～39 题题干', '天南大学准备选派两名研究生、三名本科生到山村小学支教。经过个人报名和民主评议，最终人选将在研究生赵婷、唐玲、殷倩 3 人和本科生周艳、李环、文琴、徐昂、朱敏 5 人中产生。按规定，同一学院或者同一社团至多选派一人。已知：
（1） 唐玲和朱敏均来自数学学院。
（2） 周艳和徐昂均来自文学院。
(3) 李环和朱敏均来自辩论协会。
![2015年38~39题共享题干原卷切片](images/2015_shared_38_39.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [38, 39]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (370, 6, 2015, '第 41～42 题题干', '某大学运动会即将召开，经管学院拟组建一支 12 人的代表队参赛，参赛队员将从该院 4 个年级的学生中选拔。学校规定：每个年级都须在长跑、短跑、跳高、跳远、铅球 5 个项目中选择 1~2 项参加比赛，其余项目可任意选择；一个年级如果选择长跑，就不能选择短跑或跳高；一个年级如果选择跳远，就不能选择长跑或铅球；每名队员只参加 1 项比赛。已知该院：
（1） 每个年级均有队员被选拔进入代表队。
（2） 每个年级被选拔进入代表队的人数各不相同。
(3) 有两个年级的队员人数相乘等于另一个年级的队员人数。
![2015年41~42题共享题干原卷切片](images/2015_shared_41_42.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [41, 42]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (371, 6, 2015, '第 54～55 题题干', '某高校有数学、物理、化学、管理、文秘、法学等 6 个专业毕业生需要就业，现有风云、怡和、宏宇三家公司前来学校招聘。已知，每家公司只招聘该校上述 2 至 3 个专业的若干毕业生，且需要满足以下条件：
（1） 招聘化学专业的公司也招聘数学专业。
（2） 怡和公司招聘的专业，风云公司也招聘。
(3) 只有一家公司招聘文秘专业，且该公司没有招聘物理专业。
(4) 如果怡和公司招聘管理专业，那么也招聘文秘专业。
(5) 如果宏宇公司没有招聘文秘专业，那么怡和公司招聘文秘专业。
![2015年54~55题共享题干原卷切片](images/2015_shared_54_55.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [54, 55]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (372, 7, 2015, '论证有效性分析 (30 分)', '有一段时期，我国部分行业出现了生产过剩现象。一些经济学家对此忧心忡忡，建议政府采取措施加以应对，以免造成资源浪费，影响国民经济正常运行。这种建议看似有理，其实未必正确。

首先，我国部分行业出现的生产过剩并不是真正的生产过剩。道理很简单，在市场经济条件下，生产过剩实际上只是一种假象。只要生产企业开拓市场、刺激需求，就能扩大销售，生产过剩马上就可以化解。退一步说，即使出现了真正的生产过剩，市场本身也会进行自动调节。

其次，经济运行是一个动态变化的过程，产品的供求不可能达到绝对的平衡状态，因而生产过剩是市场经济的常见现象。既然如此，那么生产过剩也就是经济运行的客观规律。因此，如果让政府采取措施进行干预，那就违背了经济运行的客观规律。

再次，生产过剩总比生产不足好。如果政府的干预使生产过剩变成了生产不足，问题就会更大。因为生产过剩未必会造成浪费，反而可以因此增加物资储备以应对不时之需。如果生产不足，就势必造成供不应求的现象，让人们重新去过缺衣少食的日子，那就会影响社会的和谐与稳定。

总之，我们应该合理定位政府在经济运行中的作用。政府要有所为，有所不为。政府应该管好民生问题。至于生产过剩或生产不足，应该让市场自动调节，政府不必干预。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (373, 7, 2015, '论说文 (35 分)', '孟子曾引用阳虎的话：“为富，不仁矣；为仁，不富矣。”（《孟子·滕文公上》）这段话表明了古人对当时社会上“为富”“为仁”现象的一种态度，以及对两者之间关系的一种思考。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (374, 6, 2016, '第 43～44 题题干', '某皇家园林依中轴线布局，从前到后依次排列着七个庭院。这七个庭院分别以汉字“日”“月”“金”“木”“水”“火”“土”来命名。已知：
（1） “日”字庭院不是最前面的那个庭院。
（2） “火”字庭院和“土”字庭院相邻。
(3) “金”“月”两庭院间隔的庭院数与“木”“水”两庭院间隔的庭院数相同。
![2016年43~44题共享题干原卷切片](images/2016_shared_43_44.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [43, 44]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (375, 6, 2016, '第 52～53 题题干', '钟医生：“通常，医学研究的重要成果在杂志上发表之前需要经过匿名评审，这需要耗费不少时间。如果研究者能放弃这段等待时间而事先公开其成果，我们的公共卫生水平就可以伴随着医学发现更快获得提高。因为新医学信息的及时公布将允许人们利用这些信息提高他们的健康水平。”
![2016年52~53题共享题干原卷切片](images/2016_shared_52_53.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [52, 53]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (376, 6, 2016, '第 54～55 题题干', '江海大学的校园美食节开幕了，某女生宿舍有 5 人积极报名参加此次活动，她们的姓名分别为金粲、木心、水仙、火珊、土润。举办方要求，每位报名者只做一道菜品参加评比，但需自备食材。限于条件，该宿舍所备食材仅有 5 种：金针菇、木耳、水蜜桃、火腿和土豆，要求每种食材只能有 2 人选用，每人又只能选用 2 种食材，并且每人所选食材名称的第一个字与自己的姓氏均不相同。已知：
（1） 如果金粲选水蜜桃，则水仙不选金针菇。
（2） 如果木心选金针菇或土豆，则她也须选木耳。
(3) 如果火珊选水蜜桃，则她也须选木耳和土豆。
(4) 如果木心选火腿，则火珊不选金针菇。
![2016年54~55题共享题干原卷切片](images/2016_shared_54_55.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [54, 55]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (377, 7, 2016, '论证有效性分析 (30 分)', '现在人们常在谈论大学毕业生就业难的问题，其实大学生的就业并不难。

据国家统计局数据，2012 年我国劳动年龄人口比 2011 年减少了 345 万，这说明我国劳动力的供应从过剩变成了短缺。据报道，近年长三角等地区频频出现“用工荒”现象，2015 年第二季度我国岗位空缺与求职人数的比率约为 1.06，表明劳动力市场需求大于供给。因此，我国的大学生毕业生其实是供不应求的。

还有，一个人受教育程度越高，他的整体素质也就越高，适应能力就越强，当然也就越容易就业。大学生显然比其他社会群体更容易就业，再说大学生就业难就没有道理了。

实际上，一部分大学生就业难，是因为其所学专业与市场需求不相适应，或对就业岗位的要求过高。因此，只要根据市场需求调整高校专业设置，对大学生进行就业教育以改变他们的就业观念，鼓励大学生自主创业，那么大学生就业难问题将不复存在。

总之，大学生的就业并不是什么问题，我们大可不必为此顾虑重重。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (378, 7, 2016, '论说文 (35 分)', '亚里士多德说：“城邦的本质在于多样性，而不在于一致性。……无论是家庭还是城邦，它们的内部都有着一定的一致性。不然的话，它们是不可能组建起来的。但这种一致性是有一定限度的。……同一种声音无法实现和谐，同一个音阶也无法组成旋律。城邦也是如此，它是一个多面体。人们只能通过教育使存在着各种差异的公民统一起来组成一个共同体。”', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (379, 6, 2017, '第 33～34 题题干', '丰收公司邢经理需要在下个月赴湖北、湖南、安徽、江西、江苏、浙江、福建 7 省进行市场需求调研，各省均调研一次。他的行程需满足如下条件：
（1） 第一个或最后一个调研江西省。
（2） 调研安徽省的时间早于浙江省，在这两省的调研之间调研除了福建省的另外两省。
(3) 调研福建省的时间安排在调研浙江省之前或刚好调研完浙江省之后。
(4) 第三个调研江苏省。
![2017年33~34题共享题干原卷切片](images/2017_shared_33_34.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [33, 34]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (380, 6, 2017, '第 51～52 题题干', '六一儿童节到了，幼儿园老师为班上的小明、小雷、小刚、小芳、小花五位小朋友准备了红、橙、黄、绿、青、蓝、紫七份礼物。已知所有礼物都送了出去，每份礼物只能由一人获得，每人最多获得两份礼物。另外，礼物派送还需要满足如下要求：
（1） 如果小明收到橙色礼物，则小芳会收到蓝色礼物。
（2） 如果小雷没有收到红色礼物，则小芳不会收到蓝色礼物。
(3) 如果小刚没有收到黄色礼物，则小花不会收到紫色礼物。
(4) 没有人既能收到黄色礼物，又能收到绿色礼物。
(5) 小明只收到橙色礼物，而小花只收到紫色礼物。
![2017年51~52题共享题干原卷切片](images/2017_shared_51_52.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [51, 52]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (381, 6, 2017, '第 54～55 题题干', '某影城将在“十一”黄金周 7 天（周一至周日）放映 14 部电影，其中，有 5 部科幻片、3 部警匪片、3 部武侠片、2 部战争片和 1 部爱情片。限于条件，影城每天放映两部电影。已知：
（1） 除两部科幻片安排在周四外，其余 6 天每天放映的两部电影都属于不同类别。
（2） 爱情片安排在周日。
(3) 科幻片与武侠片没有安排在同一天。
(4) 警匪片和战争片没有安排在同一天。
![2017年54~55题共享题干原卷切片](images/2017_shared_54_55.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [54, 55]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (382, 7, 2017, '论证有效性分析 (30 分)', '如果我们把古代荀子、商鞅、韩非等人的一些主张归纳起来，可以得出如下一套理论：

人的本性是“好荣恶辱，好利恶害”的，所以人们都会追求奖赏、逃避刑罚。因此拥有足够权力的国君只要利用赏罚就可以把臣民治理好了。

既然人的本性是好利恶害的，那么在选拔官员时，既没有可能也没有必要去寻求那些不求私利的廉洁之士，因为世界上根本不存在这样的人。廉政建设的关键，其实只在于任用官员之后有效地防止他们以权谋私。

怎样防止官员以权谋私呢？国君通常依靠设置监察官的方法。这种方法其实是不合理的。因为监察官也是人，也是好利恶害的，所以依靠监察官去制止其他官吏以权谋私，就是让一部分以权谋私者去制止另一部分人以权谋私，结果只能使他们共谋私利。

既然依靠设置监察官的方法不合理，那么依靠什么呢？可以利用赏罚的方法来促使臣民去监督。谁揭发官员的以权谋私就奖赏谁，谁不揭发官员的以权谋私就惩罚谁，臣民出于好利恶害的本性就会揭发官员的以权谋私。这样，以权谋私的罪恶行为就无法藏身，就是最贪婪的人也不敢以权谋私了。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (383, 7, 2017, '论说文 (35 分)', '一家企业遇到了这样一个问题：究竟是把有限的资金用于扩大生产呢，还是用于研发新产品？

有人主张投资扩大生产，因为根据市场调查，原产品还可以畅销三到五年，由此可以获得丰厚的利润。

有人主张投资研发新产品，因为这样做虽然有很大的风险，但风险背后可能有数倍于甚至数十倍于前者的利润。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (384, 6, 2018, '第 30～31 题题干', '某工厂有一员工宿舍住了甲、乙、丙、丁、戊、己、庚 7 人，每人每周需轮流值日一天，且每天仅安排一人值日，他们值日的安排还需满足以下条件：
（1） 乙周二或周六值日。
（2） 如果甲周一值日，那么丙周三值日且戊周五值日。
(3) 如果甲周一不值日，那么己周四值日且庚周五值日。
(4) 如果乙周二值日，那么己周六值日。
![2018年30~31题共享题干原卷切片](images/2018_shared_30_31.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [30, 31]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (385, 6, 2018, '第 40～41 题题干', '某海军部队有甲、乙、丙、丁、戊、己、庚 7 艘舰艇，拟组成两个编队出航，第一编队编列 3 艘舰艇，第二编队编列 4 艘舰艇。编列需满足以下条件：
（1） 航母己必须编列在第二编队。
（2） 戊和丙至多有一艘编列在第一编队。
(3) 甲和丙不在同一编队。
(4) 如果乙编列在第一编队，则丁也必须编列在第一编队。
![2018年40~41题共享题干原卷切片](images/2018_shared_40_41.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [40, 41]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (386, 6, 2018, '第 47～48 题题干', '一江南园林拟建松、竹、梅、兰、菊 5 个园子。该园林拟设东、南、北 3 个门，分别位于其中的 3 个园子。这 5 个园子的布局满足如下条件：
（1） 如果东门位于松园或菊园，那么南门不位于竹园。
（2） 如果南门不位于竹园，那么北门不位于兰园。
(3) 如果菊园在园林的中心，那么它与兰园不相邻。
(4) 兰园与菊园相邻，中间连着一座美丽的廊桥。
![2018年47~48题共享题干原卷切片](images/2018_shared_47_48.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [47, 48]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (387, 6, 2018, '第 54～55 题题干', '某校四位女生施琳、张芳、王玉、杨虹与四位男生范勇、吕伟、赵虎、李龙进行中国象棋比赛。他们被安排在四张桌上，每桌一男一女对弈，四张桌从左到右分别记为 1、2、3、4 号，每对选手需要进行四局比赛。比赛规定：选手每胜一局得 2 分，和一局得 1 分，负一局得 0 分。前三局结束时，按分差大小排列，四对选手的总积分分别是 6：0、5：1、4：2、3：3。已知：
（1） 张芳跟吕伟对弈，杨虹在 4 号桌比赛，王玉的比赛桌在李龙比赛桌的右边。
（2） 1 号桌的比赛至少有一局是和局，4 号桌双方的总积分不是 4：2。
(3) 赵虎前三局总积分并不领先他的对手，他们也没有下成过和局。
(4) 李龙已连续输三局，范勇在前三局总积分上领先他的对手。
![2018年54~55题共享题干原卷切片](images/2018_shared_54_55.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [54, 55]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (388, 7, 2018, '论证有效性分析 (30 分)', '哈佛大学教授本杰明·史华慈 (Benjamin I. Schwartz) 在二十世纪末指出，开始席卷一切的物质主义潮流将极大地冲击人类社会固有的价值观念，造成人类精神世界的空虚。这一论点值得商榷。

首先，按照唯物主义物质决定精神的基本原理，精神是物质在人类头脑中的反映。因此，物质丰富只会充实精神世界，物质主义潮流不可能造成人类精神世界的空虚。

其次，后物质主义理论认为：个人基本的物质生活条件一旦得到满足，就会把注意点转移到非物质方面。物质生活丰裕的人，往往会更注重精神生活，追求社会公平、个人尊严，等等。

还有，最近一项对某高校大学生的抽样调查表明，有 69% 的人认为物质生活丰富可以丰富人的精神生活，有 22% 的人认为物质生活和精神生活没有什么关系，只有 9% 的人认为物质生活丰富反而会降低人的精神追求。

总之，物质决定精神，社会物质生活水平的提高会促进人类精神世界的发展。担心物质生活的丰富会冲击人类的精神世界，只是杞人忧天罢了。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (389, 7, 2018, '论说文 (35 分)', '有人说，机器人的使命，应该是帮助人类做那些人类做不了的事，而不是代替人类。技术变革会夺取一些人低端烦琐的工作岗位，最终也会创造更高端、更人性化的就业机会。例如，历史上铁路的出现抢去了很多挑夫的工作，但又增加了千万的铁路工人。人工智能也是一种技术变革，人工智能也将促进未来人类社会的发展。有人则不以为然。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (390, 6, 2019, '第 30～31 题题干', '某单位拟派遣 3 名德才兼备的干部到西部山区进行精准扶贫。报名者踊跃，经过考察，最终确定了陈甲、傅乙、赵丙、邓丁、刘戊、张已 6 名候选人。根据工作需要，派遣还需要满足以下条件：
（1） 若派遣陈甲，则派遣邓丁但不派遣张已。
（2） 若傅乙、赵丙至少派遣 1 人，则不派遣刘戊。
![2019年30~31题共享题干原卷切片](images/2019_shared_30_31.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [30, 31]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (391, 6, 2019, '第 49～50 题题干', '某食堂采购 4 类（各种蔬菜名称的后一个字相同，即为一类）共 12 种蔬菜：芹菜、菠菜、韭菜、青椒、红椒、黄椒、黄瓜、冬瓜、丝瓜、扁豆、毛豆、豇豆，并根据若干条件将其分成 3 组，准备在早、中、晚三餐中分别使用。已知条件如下：
（1） 同一类别的蔬菜不在一组。
（2） 芹菜不能在黄椒那一组，冬瓜不能在扁豆那一组。
(3) 毛豆必须与红椒或韭菜在同一组。
(4) 黄椒必须与豇豆在同一组。
![2019年49~50题共享题干原卷切片](images/2019_shared_49_50.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [49, 50]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (392, 6, 2019, '第 54～55 题题干', '某园艺公司打算在如下形状的花圃中栽种玫瑰、兰花和菊花三个品种的花卉。该花圃的形状如图 8 所示：

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 220 185" width="220" height="185" style="background: white; font-family: sans-serif;">
<polygon points="110.0,16.0 130.8,28.0 130.8,52.0 110.0,64.0 89.2,52.0 89.2,28.0" fill="none" stroke="#0f172a" stroke-width="1.8"/>
<polygon points="89.2,52.0 110.0,64.0 110.0,88.0 89.2,100.0 68.4,88.0 68.4,64.0" fill="none" stroke="#0f172a" stroke-width="1.8"/>
<polygon points="130.8,52.0 151.6,64.0 151.6,88.0 130.8,100.0 110.0,88.0 110.0,64.0" fill="none" stroke="#0f172a" stroke-width="1.8"/>
<polygon points="68.4,88.0 89.2,100.0 89.2,124.0 68.4,136.0 47.6,124.0 47.6,100.0" fill="none" stroke="#0f172a" stroke-width="1.8"/>
<polygon points="110.0,88.0 130.8,100.0 130.8,124.0 110.0,136.0 89.2,124.0 89.2,100.0" fill="none" stroke="#0f172a" stroke-width="1.8"/>
<polygon points="151.6,88.0 172.4,100.0 172.4,124.0 151.6,136.0 130.8,124.0 130.8,100.0" fill="none" stroke="#0f172a" stroke-width="1.8"/>
<text x="110" y="45" font-size="15" text-anchor="middle" fill="#0f172a">1</text>
<text x="89" y="81" font-size="15" text-anchor="middle" fill="#0f172a">2</text>
<text x="131" y="81" font-size="15" text-anchor="middle" fill="#0f172a">3</text>
<text x="68" y="117" font-size="15" text-anchor="middle" fill="#0f172a">4</text>
<text x="110" y="117" font-size="15" text-anchor="middle" fill="#0f172a">5</text>
<text x="152" y="117" font-size="15" text-anchor="middle" fill="#0f172a">6</text>
<text x="110" y="165" font-size="13" font-weight="bold" text-anchor="middle" fill="#0f172a">图 8</text>
</svg>

拟栽种的玫瑰有紫、红、白 3 种颜色，兰花有红、白、黄 3 种颜色，菊花有白、黄、蓝 3 种颜色。栽种需满足如下要求：
（1） 每个六边形格子中仅栽种一个品种、一种颜色的花。
（2） 每个品种只栽种两种颜色的花。
(3) 相邻格子中的花，其品种与颜色均不相同。
![2019年54~55题共享题干原卷切片](images/2019_shared_54_55.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [54, 55]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (393, 7, 2019, '论证有效性分析 (30 分)', '有人认为选择越多越快乐，其理由是：人的选择越多就越自由，其自主性就越高，就越感到幸福和满足，所以就越快乐。其实，选择越多可能会越痛苦。

常言道：“知足常乐。”一个人知足了才会感到快乐，世界上的事物是无穷的，所以选择也是无穷的。所谓“选择越多越快乐”，意味着只有无穷的选择才能使人感到最快乐。而追求无穷的选择就是不知足，不知足者就不会感到快乐，那就只会感到痛苦。

再说，在做出每一个选择时，首先需要我们对各个选项进行考察分析，然后再进行判断决策。选择越多，我们在考察分析选项时势必付出更多的精力，也就势必带来更多的烦恼和痛苦。事实也正是如此。我们在做考卷中的选择题时，选项越多选择起来就越麻烦，也就越感到痛苦。

还有，选择越多，选择时产生失误的概率就越高，由于选择失误而产生的后悔就越多，因而产生的痛苦也就越多。有人因为飞机晚点而后悔没选坐高铁，就是因为可选交通工具多样而造成的。如果没有高铁可选，就不会有这种后悔和痛苦。

退一步说，即使其选择没有绝对的对错之分，也肯定有优劣之分。人们做出某一选择后，可能会觉得自己的选择并非最优而产生懊悔，从这种意义上说，选择越多，懊悔的概率就越大，也就越痛苦。很多股民懊悔自己没有选好股票而未赚到更多的钱，从而痛苦不已，无疑是因为可选购的股票太多造成的。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (394, 7, 2019, '论说文 (35 分)', '知识的真理性只有经过检验才能得到证明。论辩是纠正错误的重要途径之一，不同观点的冲突会暴露错误而发现真理。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (395, 6, 2020, '第 31～32 题题干', '“立春”“春分”“立夏”“夏至”“立秋”“秋分”“立冬”“冬至”是我国二十四节气中的八个节气，“凉风”“广莫风”“明庶风”“条风”“清明风”“景风”“阊阖风”“不周风”是八种节风。上述八个节气与八种节风之间一一对应。已知：
（1）“立秋”对应“凉风”。
（2）“冬至”对应“不周风”“广莫风”之一。
（3）若“立夏”对应“清明风”，则“夏至”对应“条风”或者“立冬”对应“不周风”。
（4）若“立夏”不对应“清明风”或者“立春”不对应“条风”，则“冬至”对应“明庶风”。
![2020年31~32题共享题干原卷切片](images/2020_shared_31_32.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [31, 32]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (396, 6, 2020, '第 37～38 题题干', '放假 3 天，小李夫妇除安排 1 天休息之外，其他 2 天准备做 6 件事：①购物（这件事编号为①，以此类推）；②看望双方父母；③郊游；④带孩子去游乐场；⑤去市内公园；⑥去电影院看电影。
他们商定：
（1）每件事均做一次，且在 1 天内做完，每天至少做 2 件事。
（2）④和⑤安排在同一天完成。
（3）②在③之前的 1 天完成。
![2020年37~38题共享题干原卷切片](images/2020_shared_37_38.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [37, 38]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (397, 6, 2020, '第 46～47 题题干', '某公司甲、乙、丙、丁、戊 5 人爱好出国旅游。去年，在日本、韩国、英国和法国 4 国中，他们每人都去了其中的 2 个国家旅游，且每个国家总有他们中的 2～3 人去旅游。已知：
（1）如果甲去韩国，则丁不去英国。
（2）丙和戊去年总是结伴出国旅游。
（3）丁和乙只去欧洲国家旅游。
![2020年46~47题共享题干原卷切片](images/2020_shared_46_47.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [46, 47]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (398, 6, 2020, '第 54～55 题题干', '某项测试共有 4 道题，每道题给出 A、B、C、D 四个选项，其中只有一项是正确答案。现有张、王、赵、李 4 人参加了测试，他们的答题情况和测试结果如表 3 所示：
![2020年54~55题共享题干原卷切片](images/2020_shared_54_55.png)
表 3
| 答题者 | 第一题 | 第二题 | 第三题 | 第四题 | 测试结果 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| 张 | A | B | A | B | 均不正确 |
| 王 | B | D | B | C | 只答对 1 题 |
| 赵 | D | A | A | B | 均不正确 |
| 李 | C | C | B | D | 只答对 1 题 |', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [54, 55]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (399, 7, 2020, '论证有效性分析 (30 分)', '北京将联手张家口共同举办 2022 年冬季奥运会，中国南方的一家公司决定在本地投资建立一家商业性的冰雪运动中心。这家公司认为，该中心一旦投入运营，将获得可观的经济收益，这是因为：

北京与张家口共同举办冬奥会，必然会在中国掀起一股冰雪运动热潮。中国南方许多人从未有过冰雪运动的经历，会出于好奇心而投身于冰雪运动，这正是一个千载难逢的绝好商机，不能轻易错过。

而且，冰雪运动与广场舞、跑步等不一样，需要一定的运动用品，例如冰鞋、滑雪板与运动服装，等等。这些运动用品价格不菲而具有较高的商业利润。如果在开展商业性冰雪运动的同时也经营冬季运动用品，则公司可以获得更多的利润。

另外，目前中国网络购物已经成为人们的生活习惯，但相对于网络商业，人们更青睐直接体验式的商业模态，而商业性冰雪运动正是直接体验式的商业模态，无疑具有光明的前景。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (400, 7, 2020, '论说文 (35 分)', '据报道，美国航天飞机“挑战者”号采用了斯沃克公司的零配件，该公司的密封圈技术专家博易斯乔利多次向公司高层提醒：低温会导致橡胶密封圈脆裂而引发重大事故。但是，这一意见一直没有受到重视。

1986 年 1 月 27 日，佛罗里达州卡纳维拉尔角发射场的气温降到零度以下，美国宇航局再次打电话给斯沃克公司，询问其对航天飞机的发射还有没有疑虑之处。为此，斯沃克公司召开会议，博易斯乔利坚持认为不能发射，但公司高层认为他所持理由不够充分，于是同意宇航局发射。

1 月 28 日上午，航天飞机离开发射平台，仅过了 73 秒，悲剧就发生了。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (401, 6, 2021, '第 40～41 题题干', '冬奥组委会官网开通全球招募系统，正式招募冬奥会志愿者。张明、刘伟、庄敏、孙兰、李梅 5 人在一起讨论报名事宜。他们商量的结果如下：

（1）如果张明报名，则刘伟也报名。
（2）如果庄敏报名，则孙兰也报名。
（3）只要刘伟和孙兰两人中至少有 1 人报名，则李梅也报名。

后来得知，他们 5 人中恰有 3 人报名了。
![2021年40~41题共享题干原卷切片](images/2021_shared_40_41.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [40, 41]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (402, 6, 2021, '第 47～48 题题干', '某剧团拟将历史故事“鸿门宴”搬上舞台，该剧有项王、沛公、项伯、张良、项庄、樊哙、范增 7 个主要角色，甲、乙、丙、丁、戊、己、庚 7 名演员每人只能扮演其中一个角色，且每个角色只能由其中一人扮演。根据各演员的特点，角色安排如下：

（1）如果甲不扮演沛公，则乙扮演项王。
（2）如果丙或己扮演张良，则丁扮演范增。
（3）如果乙不扮演项王，则丙扮演张良。
（4）如果丁不扮演樊哙，则庚或戊扮演沛公。
![2021年47~48题共享题干原卷切片](images/2021_shared_47_48.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [47, 48]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00')
ON CONFLICT DO NOTHING;
INSERT INTO question_groups (id, module_id, year, title, material, material_format, material_image, options, extra, created_at, updated_at) VALUES
  (403, 6, 2021, '第 54～55 题题干', '某高铁线路设有“东沟”“西山”“南镇”“北阳”“中丘”5 座高铁站。该线路有甲、乙、丙、丁、戊 5 趟车运行。这 5 座高铁站中，每站恰好有 3 趟车停靠，且甲车和乙车停靠的站均不相同。已知：

（1）若乙车或丙车至少有一车在“北阳”停靠，则它们均在“东沟”停靠。
（2）若丁车在“北阳”停靠，则丙、丁和戊车均在“中丘”停靠。
（3）若甲、乙和丙车中至少有 2 趟车在“东沟”停靠，则这 3 趟车均在“西山”停靠。
![2021年54~55题共享题干原卷切片](images/2021_shared_54_55.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [54, 55]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (404, 7, 2021, '论证有效性分析 (30 分)', '常言道：“耳听为虚，眼见为实。”但实际“眼见未必为实”。从哲学上讲，事物表相不等于事物真相。我们亲眼看到的显然不是事物真相。只有将表相加以分析，透过现象看本质才能看到真相。换言之，我们看到的未必是真实情况，即“所见未必为实”。

举例来说，人们都看到了旭日东升、夕阳西下，也就是说，太阳绕地球转，但是，这只是人们站在地球上看到的表象而已，其实这是地球自转造成的。由此可见，眼见者未必实。

我国古代哲学家老子早就看到了这一点。他说过，人们只看到了房子的“有”（有形的结构），但人们没有看到“无”（房子中无形的空间）才有实际效用。这也说明眼所见者未必实，未见者为实。

老子还说，讲究表面的礼节是“忠信之薄”的表现。韩非解释时举例说，父母和子女因为感情深厚而不讲究礼节，可见讲究礼节是感情不深的表现。现在人们把那种客气的行为称作“见外”，也是这个道理。这其实也是一种“眼所见者未必实”的现象。因此，如果你看到有人对你很客气，就认为他对你好，那就错了。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (405, 7, 2021, '论说文 (35 分)', '我国著名实业家穆藕初在《实业与教育之关系》中指出，教育之重点在道德教育（如责任心和公共心之养成、机械心之拔除）和科学教育（如观察力、推论力、判断力之养成）。完全受此两种教育，实业界中坚人物可成。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (406, 6, 2022, '第 41～42 题题干', '![2022年41~42题共享题干原卷切片](images/2022_shared_41_42.png)
本科生小刘拟在 4 个学年中选修甲、乙、丙、丁、戊、己、庚、辛 8 门课程，每个学年选修其中的 1～3 门课程，每门课程均在其中的一个学年修完。同时还满足：
（1）后 3 个学年选修的课程数量均不同；
（2）丙、己和辛课程安排在一个学年，丁课程安排在紧接其后的一个学年；
（3）若第 4 学年至少选修甲、丙、丁中的 1 门课程则第 1 学年仅选修戊、辛 2 门课程。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [41, 42]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (407, 6, 2022, '第 45～46 题题干', '![2022年45~46题共享题干原卷切片](images/2022_shared_45_46.png)
某电影院制定未来一周的排片计划。他们决定，周二至周日（周一休息）每天放映动作片、悬疑片、科幻片、纪录片、战争片、历史片 6 类型中的一种，各不重复。已知排片还有如下要求：
（1）如果周二或周五放映悬疑片，则周三放映科幻片；
（2）如果周四或周六放映悬疑片，则周五放映战争片；
（3）战争片必须在周三放。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [45, 46]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (408, 6, 2022, '第 49～50 题题干', '![2022年49~50题共享题干原卷切片](images/2022_shared_49_50.png)
某校文学社王、李、周、丁 4 个人每人只爱好诗歌、散文、戏剧、小说 4 种文学形式中的一种，且各不相同；他们每人只创作了上述 4 种形式中的一种作品，且形式各不相同；他们创作的作品形式与各自的文学爱好均不同。已知：
（1）若王没有创作诗歌，则李爱好小说；
（2）若王没有创作诗歌，则李创作小说；
（3）若王创作诗歌，则李爱好小说且周爱好散文。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [49, 50]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (409, 6, 2022, '第 54～55 题题干', '![2022年54~55题共享题干原卷切片](images/2022_shared_54_55.png)
某特色建筑项目评选活动设有纪念建筑、观演建筑、会堂建筑、商业建筑、工业建筑 5 个门类的类项。甲、乙、丙、丁、戊、己 6 位建筑师均有 2 个项目入选上述不同门类的类项，且每个门类有上述 6 人的 2～3 个项目入选。已知：
（1）若甲或乙至少有一个项目入选观演建筑或工业建筑，则乙、丙入选的项目均是观演建筑和工业建筑；
（2）若乙或丁至少有一个项目入选观演建筑或会堂建筑，则乙、丁、戊入选的项目均是纪念建筑和工业建筑；
（3）若丁至少有一个项目入选纪念建筑或商业建筑，则甲、己入选的项目均在纪念建筑、观演建筑和商业建筑之中。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [54, 55]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (410, 7, 2022, '论证有效性分析', NULL, 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (411, 7, 2022, '论说文', NULL, 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (412, 6, 2023, '第 31～32 题题干', '![2023年31~32题共享题干原卷切片](images/2023_shared_31_32.png)
某中学举行田径运动会，高二(3)班甲、乙、丙、丁、戊、己 6 人报名参赛。在跳远、跳高和铅球 3 项比赛中，他们每人都报名 1～2 项。其中 2 人报名跳远，3 人报名跳高，3 人报名铅球。另外，还知道：
（1）如果甲、乙至少有 1 人报名铅球，则丙也报名铅球。
（2）如果己报名跳高，则乙和己均报名跳远。
（3）如果丙、戊至少有 1 人报名铅球，则己报名跳高。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [31, 32]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (413, 6, 2023, '第 37～38 题题干', '![2023年37~38题共享题干原卷切片](images/2023_shared_37_38.png)
某研究所甲、乙、丙、丁、戊 5 人拟定去我国四大佛教名山普陀山、九华山、五台山、峨眉山考察，他们每人去了上述两座名山，且每座名山均有其中的 2～3 人前往，丙与丁结伴考察，已知：
（1）如果甲去五台山，则乙和丁都去五台山。
（2）如果甲去峨眉山，则丙和戊都去峨眉山。
（3）如果甲去九华山，则戊去九华山和普陀山。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [37, 38]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (414, 6, 2023, '第 46～47 题题干', '![2023年46~47题共享题干原卷切片](images/2023_shared_46_47.png)
某单位购买了《尚书》《周易》《诗经》《论语》《老子》《孟子》各 1 本，分发给甲、乙、丙、丁、戊 5 个部门，每个部门至少 1 本。已知：
（1）若《周易》《老子》《孟子》至少有 1 本分发给甲或乙部门，则《尚书》分发给丁部门且《论语》分发给戊部门。
（2）若《诗经》《论语》至少有 1 本分发给甲或乙部门，则《周易》分发给丙部门且《老子》分发给戊部门。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [46, 47]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (415, 6, 2023, '第 54～55 题题干', '![2023年54~55题共享题干原卷切片](images/2023_shared_54_55.png)
某机关甲、乙、丙、丁 4 人参加本年度综合考评。在德、能、勤、绩、廉 5 个方面的单项考评中，他们之中都恰有 3 人被评为“优秀”，但没有人 5 个单项均被评为“优秀”。已知：
（1）若甲和乙在德方面均被评为“优秀”，则他们在廉方面也均被评为“优秀”。
（2）若乙和丙在德方面均被评为“优秀”，则他们在绩方面也均被评为“优秀”。
（3）若甲在廉方面被评为“优秀”，则甲和丁在绩方面均被评为“优秀”。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [54, 55]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (416, 7, 2023, '论证有效性分析', NULL, 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (417, 7, 2023, '论说文', NULL, 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (418, 6, 2024, '第 35～36 题题干', '某大学进行校园形象动物评选，对于喜鹊、松鼠、狐理、刺猬、乌鸦和白鹭6 种动物能否进入初选，有人预测如下;
(1)上述6 种动物中若至少有4 种入选，则刺猬和松鼠均入选
(2)若松鼠、狐狸和乌鸦中至少有1 种入选，则喜鹊入选，而刺猬不会入选。
评选结果表明，上述预测正确。
![2024年35~36题共享题干原卷切片](images/2024_shared_35_36.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [35, 36]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (419, 6, 2024, '第 54～55 题题干', '甲、乙、丙、丁4 位记者对张、陈、王、李4 位市民就民生问题进行了访谈。每次访谈均是1 对1 进行，每个人均进行或接受了至少1 次访谈，访谈共进行了6 次。已知:
(1)若甲、丙至少有1 人访谈了陈，则乙分别访谈了王、李各2 次；
(2)着乙、丁至少有1 人访谈了陈，则王只分别接受了丙、丁各1 次访谈。
![2024年54~55题共享题干原卷切片](images/2024_shared_54_55.png)', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [54, 55]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (420, 7, 2024, '论证有效性分析 (30 分)', '人才是社会经济发展的重要因素，许多单位都十分注重培养自己需要的人才。其实，人才除了靠自己培养，还应该靠引进。

常言道：“十年树木，百年树人。”这说明培养人才需要相当长的时间。即使不需要一百年，现在把一个人从小学培养到大学毕业，至少也要十五六年。由此可见，靠自己单位来培养人才根本不能解决当务之急。

其次，只注重培养而不注重引进人才并留住人才，结果往往事与愿违。例如，企业辛辛苦苦培养的一些人才跳槽了，一些高校的优秀毕业生出国了。因此，只着眼于培养，只能是为他人作嫁衣裳。

再次，从历史上来看，秦孝公靠商鞅变法使秦国强大了，而商鞅是卫国人，是秦孝公招揽引进的。可见，招揽引进人才，就能使国家强大起来。

可喜的是，如今不少单位出台了各种措施，引进了越来越多的人才。这样，我国的人才数量必将大幅增长，国家就会更加富强了。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (421, 7, 2024, '论说文 (35 分)', '发散性思维是指不依常规、寻求变异和多种答案的思维方式。具有这种思维形式的人，其言行往往会与众不同。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (422, 6, 2025, '第 39～40 题题干', '![2025年39~40题共享题干原卷切片](images/2025_shared_39_40.png)
全球气候正在变暖。权威科学报告显示，最近 50 年的全球气候变暖主要是人类燃烧化石燃料导致的。全球气候变暖已经给人类的生存和发展带来巨大危害。当前，人类的生产生活排放正在逼近多个气候临界点，一旦突破这些临界点，人类的未来将面临巨大风险。如何应对这样的气候风险？以下几位专家相继提出不同看法：
甲：各国应当尽快停止依赖化石燃料，转向开发风能、水能、太阳能等清洁能源。
乙：有些发展中国家由于经济、技术等条件的限制，目前还无法很快实现能源转型。
丙：当前气候风险巨大，不能尽快实现能源转型的国家就是在破坏人类的共同家园。
丁：全球气候变暖主要是发达国家 200 多年的工业排放导致的，他们更应对此负责。
戊：若要求发展中国家尽快实现能源转型，发达国家就必须向他们提供资金和技术。
己：所谓气候风险目前还存在不确定性，在此情况下花费巨大代价去应对并不明智。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [39, 40]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (423, 6, 2025, '第 50～51 题题干', '![2025年50~51题共享题干原卷切片](images/2025_shared_50_51.png)
在欣赏一幅古代山水画时，某人发现在一片山水屋舍之间，有主人、童子、访客和垂钓 4 种人物共 6 人点缀其中。3 名访客正走在门外的小桥上高声呼喊，画中的主人正要打开院门迎客，童子正在院中煮茶，1 名钓者正在远离人群的一条小溪旁安静垂钓。赏画人将这 6 人当作甲、乙、丙、丁、戊、己，并且设想：
(1) 如果甲是主人，则乙和丙均是访客；
(2) 如果丙是访客，则己在院外且甲是童子；
(3) 如果丙和丁至多有一人是访客，则甲是主人且戊在院内。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [50, 51]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (424, 6, 2025, '第 52～53 题题干', '![2025年52~53题共享题干原卷切片](images/2025_shared_52_53.png)
某次考试有 10 道选择题，小李、小王、小文 3 人均只答对其中 6 道题。已知：
(1) 没有人连续答对 3 道题；
(2) 小李第 2、4、9 题答错了，小王第 1、5、8 题答错了，小文第 3、6、9 题答错了。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [52, 53]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (425, 6, 2025, '第 54～55 题题干', '![2025年54~55题共享题干原卷切片](images/2025_shared_54_55.png)
某学院尚余 9 个考场的监考任务供甲、乙、丙、丁、戊 5 位老师选择。已知，每场考试 2 小时，每位老师均需监考 2~3 个考场；有 2 个考场要求其中 2 人共同监考；其余 7 个考场要求单独监考，各需 1 名监考人员。这 9 个考场的时间安排如下：
| 时间/星期 | 星期一 | 星期二 | 星期三 | 星期四 | 星期五 |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **上午**<br>09:00~11:00 | 已安排 | 1 个考场 | 1 个考场 | 已安排 | 1 个考场 |
| **下午**<br>14:00~16:00 | 已安排 | 无监考 | 例会 | 2 个考场 | 已安排 |
| **晚上**<br>18:30~20:30 | 1 个考场<br>(2 人监考) | 1 个考场 | 1 个考场 | 1 个考场<br>(2 人监考) | 已安排 |
对于监考安排，丙、丁没有任何要求，但其他 3 位老师有如下要求：
甲：我的监考需安排在晚上，但不要连续两个晚上都安排监考；
乙：若我的监考没有都安排在前三天，则有一场需安排我和丙在同一天同一时间监考；
戊：我想监考三场，但都不要安排在上午。
事后得知，这 3 位老师的要求均得到了满足。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [54, 55]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (426, 7, 2025, '论证有效性分析', '有位西方哲学家曾经指出，一个人在已有的知识体系、价值观念、思维方式等因素的影响下，会形成特定的主观立场，即“前见”。实际上，人们在相互沟通与理解外部世界时无法摆脱这一“前见”。早在先秦时期庄子就说过，人们认为毛嫱是美女，但鱼见到毛嫱只会惊恐游走，这些都表明，人们在相互沟通与理解过程中，主观立场造成了很大障碍。
首先，不同个体交流时无法避免偏见，偏见是每个人都可能拥有的，这一主观立场正是我们沟通与理解的障碍。我们对喜欢的人往往会宽厚包容，对不喜欢的人会吹毛求疵。科学研究表明，别人对我们的实际印象与我们自认为留给别人的印象往往存在差异。
其次，性别不同也会带来主观立场的不同，从而导致沟通障碍。比如，家庭中丈夫和妻子在思维方式上存在不小的差异，丈夫往往偏重理性，而妻子则偏重感性，所以双方从各自的主观立场出发讨论问题时，就会产生分歧与争议。
再次，不同文化之间的交流与理解也存在同样问题。比如不同文化在审美标准上的主观差异通常会导致误解，与中国历史上伟大诗人李白作品相比，唐代僧人寒山的诗作更受一些美国人的喜爱。白居易的诗篇更受一些日本人青睐，所以不同文化背景下的读者在评判作家作品的高下时经常产生争议。
虽然主观立场造成了沟通与理解的障碍，但这并不意味着人们无法进行理解与沟通，千百年来通过换位思考来克服障碍，摆脱个人主观立场。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (427, 7, 2025, '论说文', '通常情况下，人们都希望被他人认可被社会承认。这种心理会促使他们去接受某种评价标准。因为只有接受了标准并身体力行，他们才能被社会肯定，否则便会被认为不合群。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (428, 6, 2026, '第 46～47 题题干', '田径赛场上，甲、乙、丙、丁、戊 5 位运动员正在进行 100 米的决赛，他们每人所穿运动服的颜色分别为红、黄、绿、白、蓝 5 种颜色中的一种。关于运动员着装的颜色情况，已知：
（1）甲穿红色或者丁穿绿色；
（2）如果甲或者丁穿红色，则乙穿黄色；
（3）如果乙穿黄色，则丙穿蓝色并且甲穿白色。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [46, 47]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (429, 6, 2026, '第 48～49 题题干', '某大学人文学院教师中，按职称高低现有教授 2 人、副教授 6 人、讲师 7 人、助教 1 人。已知甲、乙、丙、丁、戊、己、庚 7 人是该学院教师，他们现有职称情况如下：
（1）副教授的人数比讲师多；
（2）丁和己的职称都比乙和戊的高；
（3）丙和庚的职称都比甲的职称高，但都比己的低。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [48, 49]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (430, 6, 2026, '第 50～51 题题干', '某村民本周一至周五在不同地块安排了杀虫、播种、施肥、灌溉、除草 5 项农活（顺序未必对应），每天只安排其中 1 项且每项均在 1 天内完成。另外，还知道：
（1）若周一未安排除草，则周二安排施肥；
（2）若周二安排施肥，则播种安排在杀虫的后一天；
（3）若灌溉安排在除草的前面，则施肥安排在播种的前一天。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [50, 51]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (431, 6, 2026, '第 52～53 题题干', '某医学院为了增强学生对中医典籍的了解，设立了 4 个读书小组，分别阅读《黄帝内经》《神农本草经》《金匮要略》《伤寒论》4 部中医典籍，并且规定报名者至多报 2 个读书小组。小王、小李、小徐、小黄 4 人均报名参加了上述读书小组。已知：
（1）如果小李、小徐中至少有 1 人报了《伤寒论》读书小组，则他们均报了《金匮要略》读书小组；
（2）如果小王至少报了《伤寒论》读书小组或《黄帝内经》读书小组之一，则他也报了《神农本草经》读书小组。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [52, 53]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (432, 6, 2026, '第 54～55 题题干', '甲、乙、丙、丁、戊 5 位画家入选《最美中国画》美术作品展。已知，他们各自画作的主题分别是梅、兰、竹、菊、松之一。另外，还知道：
（1）如果丁画的是梅、菊之一，则甲画的是竹；
（2）如果甲画的是菊、竹之一，则戊画的是松；
（3）如果丁画的是兰、松之一，则甲画的是菊且戊画的是梅。', 'md', NULL, NULL, '{"gtype": "logic_shared", "range": [54, 55]}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (433, 7, 2026, '论证有效性分析', '以租代买，租用奢侈品就等于拥有奢侈品……

时下一些年轻人选择租物使用，租物范围越来越广，由此可见，现在人们的消费观念都转变了，从过去购买所有权转向购买使用权。

过去人们看重物品所有权，生活物品一般是自己买来用，租用怕被他人看不起。

若以租代买就可以及时体验到最新款相机带来的拍摄乐趣，这意味着，不以租代买就无法及时体验到这一乐趣。

通过以租代买形式，中低收入者也可以获得使用奢侈品的机会，实现“低价高享”的愿望，这表明奢侈品不再是高收入者的专属，中低收入者也可拥有奢侈品。

大到汽车小到充电宝，对这些商品如果人们习惯以租代买，就可避免很多浪费，如果不以租代买，就不能避免浪费。

对各种商品如果人们习惯以租代买，就可避免很多浪费，避免浪费相对来说就是增加财富。

（提示：论证有效性分析的一般要点是：概念特别是核心概念的界定和使用上是否准确并前后一致，有无各种明显的逻辑错误，该论证的论据是否支持结论，论据成立的条件是否充分等。要注意分析的内容深度、逻辑结构和语言表达。）', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (434, 7, 2026, '论说文', '在观看足球比赛时，观众们会责怪球员往往有更好的进球路径，却选择了不合格的路径，事实上，球员在球场上竞争非常激烈，没有观众所具有的全景视角。', 'md', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-11-06T04:27:42.387979+00:00', '2026-11-06T04:27:42.387979+00:00'),
  (444, 1, 2026, NULL, 'Most of us strive for self-respect — to see ourselves in a positive light, to be {{1}} of who we are. Any comments or experiences that undermine those feelings of self-worth can be uncomfortable and it’s only {{2}} to want to avoid them. But the thing is, {{3}} your self-worth really is being undermined is, to a large degree, subjective. Much of it comes down to your {{4}} of what someone said or did.

When you take things personally, you’re interpreting these situations as saying something significant and negative about you as a person. Say your boss picks holes in your sales report, and you come away feeling like this means she thinks you’re a {{5}} member of staff. Or, two of your friends cancel your {{6}} get-together at the pub and you interpret this as meaning they’re bored of you. Psychologists have a {{7}} for this way of thinking: personalisation.

But the {{8}} is that your boss might view you very highly. It’s just you made some {{9}} in the report and she wanted to point these out so that you do better next time. {{10}} , in the case of your friends cancelling, perhaps they both felt unwell that weekend or they just {{11}} their minds.

In both {{12}} — and others that we all experience — there’s another {{13}} at work that psychologists call mind reading. This is when you assume to know what other people are thinking about you, when you can’t really know without {{14}} them directly.

One simple way to avoid {{15}} personalisation and mind reading is to challenge your negative assumptions of what’s {{16}} . When you find yourself taking a situation personally, try to think of other interpretations that are less focused on you — especially in the sense of saying anything deep or {{17}} about you.

When you do this, it might help to try to put yourself in other people’s shoes. The fact your boss took the time to give you {{18}} at all means they care enough to want to help you {{19}} . When it comes to your friends — maybe it’s because your friendship is so {{20}} that they felt able to cancel at late notice.', 'text', NULL, NULL, '{"gtype": "cloze", "images": null}'::jsonb, '2026-11-07T02:19:43.697794+00:00', '2026-11-07T02:19:43.697794+00:00'),
  (445, 2, 2026, 'Text 1', 'Ask people about public libraries and a certain image springs to mind: dusty, old-fashioned, the sort of place you enjoyed as a child but, rather like a British seaside town, would you go there now? And anyway — aren’t they all closing?

The reality is startlingly different, as I discovered when the culture department commissioned me to conduct an independent review of English public libraries, published yesterday. As I visited libraries up and down the country, I was surprised to learn there are more than twice the number of libraries (2,892) as there are branches of McDonald’s.

Enter any one of them and you will find a hive of activity. While books are, and should always be, at the heart of any library, a multitude of other services are offered: employment advice, language classes or digital access and support.

There are libraries with business and intellectual property centres, which can help business owners and entrepreneurs. Many have nurses on site to carry out basic health checks, with a link to the GP’s surgery. There are libraries where young people can borrow a Fifa-standard football free.

In return for all of this, you’ll be asked for precisely nothing. There will be no charge and you will never be asked to justify or explain yourself; you will simply be welcomed in, offered help if you need it, and left alone if you do not. There is no other institution, public or private, that can say the same. Yet still our libraries are often overlooked and underappreciated. There is an overall decline in visits and many are struggling as local authorities come under continued financial pressure.

The number of libraries that have closed since 2010 is disputed. An annual survey by the Chartered Institute of Public Finance and Accountancy puts it at nearly 800 across the UK; official statistics held by the Arts Council record 230 in England. It is, of course, 230 libraries too many. So if we are to protect our libraries for future generations, we must raise awareness of them and the work they do.

The review recommends a national branding campaign to give libraries a stronger physical presence, the reintroduction of a scheme to enable members to use their card in any library in the country, and automatic memberships for children. If we don’t use them, we will end up losing them. And for those who haven’t been to a library for some time, they may be surprised by what they find.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-07T02:19:43.697794+00:00', '2026-11-07T02:19:43.697794+00:00'),
  (446, 2, 2026, 'Text 2', 'According to our research, around one in five workers in the UK talk to AI like a friend, looking for guidance on personal and professional problems. Our data shows that engaging with AI like this can leave us feeling heard and less isolated. But, with this newfound connection, many of us share sensitive, sometimes highly confidential information, even though over a third of people don’t realise that AI platforms may not be very good at keeping our secrets…secret.

For businesses, the implications are worrying. Consider Microsoft Copilot, for example. It gains Microsoft broad rights to the data inputted or outputted by any user — rights to use this data in any way it sees fit; it can even share it with third parties. This means that any sensitive business information could potentially be exposed to the world. Employers are taking note and taking action. According to our research, 25% have decided to either outright ban AI or regulate its use within their organisations. But even with these policies in place, some employees choose to break the rules. They have their reasons — around 63% of them report that using AI increases their productivity, and some even feel AI offers more help than their human colleagues.

The situation presents a delicate balance between leveraging AI for its productivity gains and risking confidential data exposure. Employers need to manage AI tools with the same level of care as any other form of data sharing or storage. There’s also a knowledge gap that needs to be addressed — 40% of individuals surveyed are unsure about who retains ownership over the content produced by AI. By instilling best practices in AI engagement and creating policies that evolve with the technology, businesses can positively shift the AI landscape.

With AI’s potential to simplify our professional lives, do the admin and enhance the work experience, it’s up to us to navigate its usage cautiously so it supports us without compromising our privacy. There’s no need to back away from progress, as long as we’re equipped with the knowledge and tools to make sure AI remains a friend. And this is where the challenge lies. There are so many products out there, being promoted with huge advertising and marketing budgets, that it’s easy to fall victim. But by building a culture of digital responsibility within our businesses, we can create a future where AI can help us without spilling the beans.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-07T02:19:43.697794+00:00', '2026-11-07T02:19:43.697794+00:00'),
  (447, 2, 2026, 'Text 3', 'Since the 2008 launch of the high-speed rail network between Rome and Milan, trains have become the preferred means of travel across Italy for locals and tourists alike. Fast trains can cover the 500km between the two cities in three hours. The network also connects Naples, Bologna, Florence and Turin. In many cases, it is the best option — in terms of travel time and cost — for both leisure and business travellers.

This is why the recent severe delays caused by numerous maintenance works have thrown the rail industry into chaos at a time when most people head on holiday, which matters for business in a country where tourism accounts for 10 percent of GDP.

Disruptions have become increasingly frequent with train delays now a fixture in Italian media coverage. Ferrovie dello Stato Italiane, the publicly controlled group that owns train operator Trenitalia and the national train network RFI, said 23 percent of all high-speed trains it operated were late in 2023.

The huge improvements in Italy’s obsolete infrastructure partly explained the disruption, said Ferrovie. RFI, the network operator, is the single largest European recovery fund beneficiary with planned investments of €24bn by 2026. Ferrovie will invest a total of €124bn in infrastructure over the next 10 years.

But lack of capacity is another problem. Transport economist Andrea Giuricin said the planned investments would bring improvements but disruptions in the meantime were inevitable. “We have a mixed system, there is no spare capacity and as soon as there’s a hiccup on the line, the situation becomes highly complex,” he said. A mixed system means that high-speed trains must travel on the regular tracks on certain routes or when passing through large cities. If there’s congestion or, for example, a local train breaks down, the entire high-speed network is affected.

One of the most important changes the upgrades will bring is the segregation of the high-speed line from the regular one in certain urban centres through the construction of underground rail links.

Improvements will also come from the high-density technology and satellite signalling that RFI has been investing in for years, say experts. It will allow for a reduction of the distance between high-speed trains travelling on the same line at any given time, which should mean a significant increase in capacity and traffic fluidity, according to Giuricin.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-07T02:19:43.697794+00:00', '2026-11-07T02:19:43.697794+00:00'),
  (448, 2, 2026, 'Text 4', 'In 2023, Chicago lost one of its most beloved street festivals. The Silver Room Block Party, staged by Hyde Park community leader Eric Williams, announced it would not return in 2024. What began as a small neighborhood gathering blossomed into a massive cultural event, welcoming tens of thousands of people each year over nearly two decades before abruptly shutting down.

Williams pointed to rising production costs and declining attendee donations as primary reasons the Silver Room Block Party could not continue, highlighting a reality that all street festival organizers face right now. The cost of producing a street festival in Chicago has skyrocketed. Security, entertainment, portable restrooms, insurance and even basics such as fencing and staffing have all become significantly more expensive. At the same time, donations at festival gates have dropped dramatically.

Chicago’s summer festivals are about more than just entertainment; they are economic engines that directly benefit the neighborhoods they’re in and the city of Chicago as a whole. Street festivals drive foot traffic to local businesses and foster the kind of cultural vibrancy that makes our city special.

We often hear people ask why we solicit donations at our entry points, especially when the city’s largest festivals like the Chicago Jazz Festival do not request donations. The fact is, unlike those large, city-produced music festivals, your neighborhood street festivals receive no city funding and rely on a combination of sponsorships, vendor fees and gate donations to cover their costs.

Wicker Park Fest has long been one of Chicago’s most anticipated summer festivals, drawing upward of 70,000 attendees for a full weekend of live indie music, local art, small business vendors and, most importantly, community connection. In 2024, Wicker Park Fest saw record-breaking attendance. Despite the turnout, gate donations reached their lowest point in our history. This year, we’ve been forced to scale back the footprint of the fest. We are eliminating a stage, booking fewer performers and making additional cuts to reduce our costs, all while striving to keep the festival as vibrant as ever, as supportive of local artists and businesses, and as true to Wicker Park’s unique spirit and reputation as festgoers have come to expect.

This summer, as you enjoy your favorite neighborhood street festival, I hope you’ll remember that they exist because of community support. A thriving summer festival season doesn’t happen by accident; it happens when we all chip in.', 'text', NULL, NULL, '{"gtype": "reading", "images": null}'::jsonb, '2026-11-07T02:19:43.697794+00:00', '2026-11-07T02:19:43.697794+00:00'),
  (449, 2, 2026, NULL, 'In an effort to support restoration programmes, specialists are developing supplies of seeds and seedlings, maintaining gene banks and sequencing the genomes of indigenous trees and other crops. Their work deals with one of the problems that could block major restoration efforts in different parts of the world.

“Where’s the planting material going to come from? That’s one big bottleneck,” says genetic-resources specialist Ramni Jamnadass.

Asia is arguably the region most neglected by global efforts to increase diversity in restoration and to study native species. Christopher Kettle, Biodiversity International’s director for forest genetic resources and restoration in Rome, says that the need for infrastructure — things such as mechanisms for collecting and storing seeds, and nurseries to raise seedlings — might be most desperate here because many trees are ‘masting’ species, which don’t produce seeds every year. People need to be ready. “Otherwise, you miss the boat, you lose all the seed and you’ve got to wait another seven years,” says Kettle. “This is a really, really critical issue for restoration in Southeast Asia, because many of the most important timber species and tree species — the ones that will lock up the most carbon — they’re all masting species.”

Climate change is a driving factor in the push to restore forests, but it also raises questions, such as where trees can thrive in the future. Climate change is also expected to alter relationships between trees, insects, diseases and other forest species. “Insects that today are a minor problem may become a major problem if they can produce three or four generations in a year,” says forest ecologist John Stanturf. This remains a significant knowledge gap. “We know enough to know that this is a concern, but we don’t know enough about how to respond to it yet. That’s a great area to be doing research.” So is soil, says Cindy Prescott, a forest ecologist at the University of British Columbia in Vancouver. “If you don’t look at the soil at the start, you can spend a lot of money and time putting in species that aren’t going to survive there.”

With so much research left to do, leaders in the field have been doing some soul-searching, and acknowledging that restoration can be motivated by — and designed to meet — different needs. “When you talk about conservation or restoration, the first question has to be restoration by whom, for whom?” says Daniel Janzen, a biologist at the University of Pennsylvania.

The question can have more than one answer. Much of the global funding for restoration is dedicated to developing it as a tool to mitigate climate change, notes restoration ecologist Pedro Brancalion. “But if you ask a farmer in Brazil if he or she is concerned about climate change, they would say, ‘No, I am concerned about water,’” he says. Their interests as stewards of the land need to be better integrated with those who have the money to support restoration.

That has been the strongest lesson of all for forest ecologist Robin Chazdon. Restoration is about more than what gets planted in the ground, she says. “Yes, it’s about forests, but it’s really about people. They are the agents of restoration.”', 'text', NULL, '{"A": "People must pay attention to the fact that some kinds of trees do not produce seeds annually.", "B": "Soil is an important element to be taken into account in forest restoration.", "C": "The purpose of restoration efforts may be different from the real needs of the people involved.", "D": "Human factors, as well as trees planted, should be emphasised in forest restoration.", "E": "The supply of seeds is a tough problem that has to be dealt with.", "F": "When it comes to restoration, we have to start with an awareness of whose interests to serve.", "G": "Some creatures in the forest that multiply fast can become a great threat to forest restoration."}'::jsonb, '{"gtype": "matching", "images": null}'::jsonb, '2026-11-07T02:19:43.697794+00:00', '2026-11-07T02:19:43.697794+00:00'),
  (450, 3, 2026, NULL, 'The influence of wearables on psychology refers to how the clothes we wear affect our thoughts, feelings, and behaviors. Clothing is not just about covering our bodies; it plays a significant role in shaping our self-perception and interactions with others.

One aspect of this influence is self-expression. The clothes we choose can reflect our personality, mood, and identity. Whether we opt for bold, colorful outfits or prefer more understated styles, our dress choices convey messages about who we are and how we want to be perceived.

Additionally, clothing can impact our confidence levels. When we wear clothes that make us feel comfortable and confident, it can positively affect our self-esteem and overall mood.

Moreover, cultural and societal influences play a significant role in shaping our dress choices. Different cultures have their norms and expectations regarding dress, which can influence the types of clothing people wear and the meanings attributed to them.', 'text', NULL, NULL, '{"gtype": "translation_full", "images": null}'::jsonb, '2026-11-07T02:19:43.697794+00:00', '2026-11-07T02:19:43.697794+00:00'),
  (451, 4, 2026, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-07T02:19:43.697794+00:00', '2026-11-07T02:19:43.697794+00:00'),
  (452, 4, 2026, NULL, NULL, 'text', NULL, NULL, '{"gtype": "writing", "images": null}'::jsonb, '2026-11-07T02:19:43.697794+00:00', '2026-11-07T02:19:43.697794+00:00'),
  (453, 7, 2026, NULL, '近年来，“排队经济”成为消费新宠。某网红奶茶店通过限制供应量制造排队假象，月营业额突破百万。由此可见，只要采用“饥饿营销”，任何餐饮品牌都能实现营业额爆发式增长。某传统老字号餐饮店生意惨淡，也打算雇佣人员排队，认为既然网红奶茶店能靠排队起死回生，老字号采用同样策略也必然能恢复往日辉煌。此外，该网红奶茶店在社交媒体上粉丝量突破百万。由此推断，该品牌必然拥有行业领先的研发体系。毕竟，粉丝量越大的品牌，其研发体系就越好；正是庞大的粉丝基数，决定了其必然具备顶尖的研发能力。值得注意的是，该品牌爆红后迅速开放加盟，半年内门店数量增加了三倍。由于门店数量与利润呈正相关，该品牌的整体净利润必然同步增加了三倍。只要不断扩大门店规模，就能保证利润持续高速增长。', 'text', NULL, NULL, '{"gtype": "gz_essay"}'::jsonb, '2026-12-02T06:39:30.856091+00:00', '2026-12-02T06:39:30.856091+00:00'),
  (454, 2, 2026, NULL, 'The digital economy was once heralded as a utopia of convenience, where consumers could access endless entertainment and services at the tap of a screen. Today, however, the utopian glow is fading, replaced by the creeping exhaustion of ''subscription fatigue.'' What began as a modest shift from ownership to access—streaming music, renting software, or subscribing to news—has morphed into a labyrinth of recurring monthly charges.

Initially, subscriptions offered undeniable value. For a fraction of the cost of buying individual albums or software discs, users gained access to vast libraries. Yet, as the model proved wildly profitable, every industry rushed to adopt it. Today, consumers are juggling multiple streaming platforms, cloud storage plans, and even hardware subscriptions. The average household now spends significantly more on digital subscriptions than they did a decade ago, often paying for services they rarely use.

This proliferation has triggered a psychological backlash. Behavioral economists point to the ''pain of paying,'' a concept suggesting that parting with money causes a literal sting in the brain. While a single upfront purchase involves one instance of this pain, subscriptions inflict it repeatedly, albeit in smaller doses. Over time, these micro-transactions accumulate, leading to a sense of financial entrapment. Furthermore, the cognitive load of managing dozens of passwords, renewal dates, and cancellation hurdles adds to the frustration.

In response, a counter-movement is emerging. Consumers are increasingly reverting to digital minimalism, ruthlessly auditing their recurring expenses, and favoring one-time purchases where possible. Some tech companies are taking note, experimenting with ad-supported tiers or lifetime licenses to win back alienated users.

Ultimately, the subscription economy faces a reckoning. While recurring revenue remains the holy grail for investors, businesses must recognize that consumer tolerance is not infinite. If companies continue to obscure cancellation processes or relentlessly hike prices, they risk driving users toward piracy or outright abandonment. The future of digital commerce may not lie in locking consumers into endless monthly contracts, but in earning their loyalty through genuine, transparent value.', 'text', NULL, NULL, '{"gtype": "reading"}'::jsonb, '2026-12-02T07:07:23.852198+00:00', '2026-12-02T07:07:23.852198+00:00'),
  (455, 2, 2026, NULL, 'In the not-so-distant past, consumers eagerly embraced the subscription economy. From streaming movies to ordering razors, the promise of convenience and personalized delivery seemed like a modern utopia. Today, however, the novelty is wearing off, giving way to a phenomenon economists are calling ''subscription fatigue.'' As monthly charges quietly accumulate, a growing number of consumers are hitting the cancel button, forcing companies to rethink their recurring-revenue models.

The shift is driven by a simple mathematical reality. A few years ago, paying $10 a month for a video service felt trivial. But when households are juggling subscriptions for streaming, software, meal kits, and gym memberships, the cumulative cost becomes staggering. According to a recent survey, the average consumer now spends over $200 a month on subscriptions, a figure that has doubled since 2020. In an era of persistent inflation and tightening household budgets, this recurring drain is increasingly scrutinized.

Moreover, the sheer volume of choices has led to decision fatigue and underutilized services. Many users find themselves paying for premium tiers of software or streaming platforms they barely use. The friction of managing dozens of passwords and billing cycles has transformed what was once a seamless experience into a bureaucratic chore. Consequently, consumers are becoming more ruthless in auditing their digital wallets, opting to cancel services that do not provide immediate, tangible value.

For businesses, the writing is on the wall. The era of acquiring customers with cheap introductory rates and relying on their inertia to maintain profits is fading. Companies must now pivot from mere acquisition to genuine retention. This means offering flexible plans, such as pausing subscriptions or providing à la carte options, rather than locking users into rigid annual contracts. Some innovative firms are even exploring ''usage-based'' pricing, where customers pay only for what they consume.

Ultimately, the subscription economy is not dying, but it is maturing. The blind gold rush of the 2010s is over. To survive in this new landscape, businesses must recognize that consumer loyalty is no longer won by convenience alone, but by delivering undeniable, continuous value. Those that fail to adapt risk becoming the next monthly charge to be ruthlessly eliminated.', 'text', NULL, NULL, '{"gtype": "reading"}'::jsonb, '2026-12-02T07:07:23.852198+00:00', '2026-12-02T07:07:23.852198+00:00'),
  (456, 2, 2026, NULL, 'The shift towards remote and hybrid work models has sparked intense debate among experts regarding its long-term impacts on productivity and well-being. Dr. Aris Thorne, a clinical psychologist, highlights the mental health benefits of eliminating daily commutes. "Workers report higher overall life satisfaction," he notes, "though they often struggle to disconnect, leading to blurred boundaries between professional and personal time." From a corporate leadership perspective, Sarah Jenkins, a Fortune 500 executive, advocates for a balanced hybrid approach. She argues that a purely remote setup stifles spontaneous innovation. "Face-to-face interactions remain crucial for complex problem-solving and team bonding," Jenkins asserts, "but offering two or three days of remote work significantly boosts employee retention and morale." Economists, however, look strictly at the empirical numbers. Prof. Michael Chen points out that initial productivity dips during the pandemic transition have largely vanished. "With the integration of advanced collaborative software and AI tools, overall output has stabilized," Chen explains. "In some knowledge-based sectors, we are even seeing a marginal increase in efficiency due to fewer office distractions." Conversely, sociologist Elena Rostova warns against the hidden costs of this flexibility. She is deeply concerned about the rise of digital surveillance and the expectation of constant availability. "The fundamental right to disconnect is being eroded," Rostova cautions. "Without strict legislative frameworks, the chronic stress from ''invisible overtime'' will eventually trigger a public health crisis." Finally, tech entrepreneur David Miller envisions a completely borderless workforce. He believes that clinging to traditional office models is a strategic error. "By embracing fully remote operations, companies can tap into a global talent pool regardless of geography," Miller states. "This flexibility is no longer just a perk; it is the ultimate competitive advantage in attracting top-tier innovators."', 'text', NULL, '{"A": "Remote work eliminates geographical barriers, allowing companies to recruit the best global talent.", "B": "A combination of office and remote work optimizes both collaborative innovation and employee satisfaction.", "C": "The absence of commuting improves mental well-being but complicates the separation of work and life.", "D": "Technological advancements have compensated for early inefficiencies, resulting in steady or improved output.", "E": "Unregulated remote work environments may lead to excessive monitoring and severe psychological burnout.", "F": "Traditional office environments are essential for maintaining strict hierarchical structures and discipline.", "G": "The financial savings from reduced office space should be reinvested into employee wellness programs."}'::jsonb, '{"gtype": "matching"}'::jsonb, '2026-12-02T07:07:23.852198+00:00', '2026-12-02T07:07:23.852198+00:00'),
  (457, 3, 2026, NULL, 'In the contemporary era dominated by digital devices, the traditional habit of deep reading is gradually being replaced by fragmented information consumption. While scrolling through social media feeds provides instant gratification, it significantly diminishes our capacity for sustained concentration, which is absolutely essential for critical thinking and complex problem-solving. Consequently, educators and psychologists are expressing growing concern over the cognitive shifts observed among young adults who have grown up entirely surrounded by interactive screens. Unlike traditional book reading that requires patience and active imagination, digital browsing often encourages a superficial engagement with texts, leaving readers with a fleeting sense of accomplishment rather than profound intellectual enrichment. Therefore, cultivating a dedicated physical space for uninterrupted reading has become an urgent necessity for those who wish to preserve their analytical skills in an increasingly distracted modern world.', 'text', NULL, NULL, '{"gtype": "translation_full"}'::jsonb, '2026-12-02T07:07:23.852198+00:00', '2026-12-02T07:07:23.852198+00:00'),
  (458, 1, 2026, NULL, 'In recent years, the trend of remote work has become increasingly {{1}} among employees and employers alike across various industries. While it offers {{2}} flexibility, allowing people to balance their professional and personal lives much more effectively than before, it also {{3}} certain challenges. One major concern is the potential for social {{4}}, especially for those who live alone. Without daily face-to-face interactions, workers may feel disconnected, {{5}} significantly impairing their mental well-being and overall job satisfaction. Furthermore, the physical boundary between work and home often becomes {{6}}, leading to longer working hours and increased stress levels that can harm productivity.

To effectively {{7}} these issues, companies need to adopt proactive management strategies and foster open communication. Regular virtual meetings and informal online chats can help {{8}} a stronger sense of community among team members. Additionally, managers should actively encourage employees to set clear working hours and take regular breaks to recharge. {{9}} creating a highly supportive environment, organizations can ensure that remote work remains a {{10}} and beneficial option for the foreseeable future, benefiting both the staff and the company.', 'text', NULL, NULL, '{"gtype": "cloze"}'::jsonb, '2026-12-02T07:21:07.761312+00:00', '2026-12-02T07:21:07.761312+00:00'),
  (3385, 2, 2026, NULL, 'In the digital age, consumers are bombarded with choices. Yet, paradoxically, the algorithms designed to navigate this abundance may be shrinking our horizons. Streaming platforms, e-commerce sites, and social media feeds rely heavily on recommendation engines to curate content. While these systems excel at keeping users engaged by feeding them more of what they already like, they inadvertently create ''filter bubbles'' that homogenize cultural consumption.

The logic behind recommendation algorithms is straightforward: maximize user retention by predicting preferences based on past behavior. If you watch a documentary about deep-sea creatures, the system suggests more marine biology content. This feedback loop is highly effective for business metrics but detrimental to serendipitous discovery. Users are rarely exposed to challenging or unfamiliar ideas, leading to a subtle narrowing of intellectual and cultural diets.

Critics argue that this algorithmic curation stifles innovation and diversity. When artists and creators realize that only certain types of content gain algorithmic traction, they may tailor their work to fit the mold, resulting in a sea of homogenized products. The ''long tail'' of niche interests, once heralded as the internet''s great democratizing force, is being overshadowed by a few highly optimized, mainstream hits.

However, some technologists defend these systems, pointing to recent advancements in ''exploration'' algorithms. These newer models intentionally inject randomness or recommend out-of-character content to break the echo chamber. While still in their infancy, such innovations suggest that the trade-off between engagement and diversity is not absolute. Furthermore, users themselves possess agency; they can actively seek out diverse sources and adjust their privacy settings to limit data tracking.

Ultimately, the impact of recommendation algorithms on consumer choice depends on how they are designed and used. If left solely to optimize short-term engagement, they will continue to narrow our cultural landscape. But if developers prioritize serendipity and users remain conscious consumers, technology could still serve as a bridge to new experiences rather than a wall that confines us.', 'text', NULL, NULL, '{"gtype": "reading"}'::jsonb, '2026-12-04T07:05:37.072676+00:00', '2026-12-04T07:05:37.072676+00:00'),
  (3386, 2, 2026, NULL, 'The modern consumer is drowning in a sea of monthly subscriptions. From streaming services and meal kits to software and even heated car seats, the subscription economy has permeated nearly every facet of daily life. Initially hailed as a convenient model that offered continuous value and predictable revenue for businesses, this paradigm is now showing signs of fracturing under the weight of consumer fatigue.

For companies, the allure of the subscription model is obvious. It transforms erratic, one-off purchases into steady, recurring revenue streams, boosting customer lifetime value and providing a cushion against market volatility. Tech giants and traditional retailers alike have eagerly pivoted to this model, lured by the promise of high-margin, predictable cash flows. Consequently, the average household now juggles dozens of recurring payments, often losing track of the cumulative financial drain.

However, the pendulum is beginning to swing back. A growing chorus of consumers is experiencing subscription fatigue, a phenomenon characterized by a reluctance to commit to yet another recurring charge. This pushback is driven by economic pressures, notably inflation, which has squeezed disposable incomes and forced households to scrutinize their monthly outgoings. Furthermore, the sheer volume of subscriptions has led to a paradox of choice and underutilization; many users find themselves paying for services they rarely use, simply because they forgot to cancel.

In response, a counter-trend is emerging: the unbundling of services. Consumers are increasingly demanding flexibility, prompting some companies to reintroduce one-time purchase options or offer ad-supported tiers that eliminate monthly fees. Retailers are also experimenting with pay-as-you-go models, allowing users to buy digital content or physical goods without the strings of a long-term commitment.

Ultimately, the subscription economy is not dead, but its unchecked expansion has reached a natural ceiling. Businesses that rely solely on locking consumers into endless billing cycles may find themselves facing high churn rates and brand resentment. The future belongs to companies that can strike a delicate balance, offering genuine, flexible value rather than merely exploiting the friction of cancellation. The era of blind subscription is over; the era of consumer empowerment has begun.', 'text', NULL, NULL, '{"gtype": "reading"}'::jsonb, '2026-12-04T07:05:37.072676+00:00', '2026-12-04T07:05:37.072676+00:00'),
  (3387, 2, 2026, NULL, 'The rapid shift to remote work has sparked intense debate among experts regarding its long-term impacts on productivity and employee well-being. Dr. Aris Thorne, an organizational psychologist, argues that while remote work offers undeniable flexibility, it severely hampers spontaneous collaboration. ''Innovation often stems from casual hallway conversations and immediate feedback,'' Thorne notes, warning that fully remote setups might gradually erode corporate culture and weaken team cohesion over time.

Conversely, Elena Rostova, a prominent tech CEO, strongly champions the remote model. She points out that her company saw a remarkable 20% increase in overall output after transitioning fully remote. ''Employees are significantly happier without the stressful daily commute, and the autonomy empowers them to manage their time more efficiently,'' Rostova asserts, believing that traditional office attendance metrics are completely outdated.

However, Prof. Marcus Lin, a sociologist, highlights a less discussed but critical issue: the inequality of home environments. He cautions that assuming remote work is universally beneficial ignores the persistent digital divide. ''Not everyone has a quiet home office or reliable high-speed internet,'' Lin explains, emphasizing that blanket remote policies might inadvertently disadvantage lower-income workers.

Seeking a practical middle ground, Sarah Jenkins, an experienced HR director, advocates for a structured hybrid approach. She believes that mandating two or three office days a week provides the best of both worlds. ''A hybrid model satisfies the fundamental human need for social interaction while preserving the deep-focus time that remote work facilitates,'' Jenkins explains, noting it significantly reduces staff turnover rates.

Finally, Dr. Chloe Vance, a health researcher, warns about the physical and mental toll of prolonged isolation. Her recent study reveals that extended remote work correlates with increased sedentary behavior and severe feelings of loneliness. ''Without intentional interventions, the lack of physical movement and face-to-face socialization poses a significant risk to long-term mental health,'' Vance concludes.', 'text', NULL, '{"A": "Remote work policies may unintentionally create unfair working conditions for certain employee groups.", "B": "Combining office attendance with remote work effectively balances social needs and focused productivity.", "C": "The absence of physical activity and in-person socializing can lead to serious psychological issues.", "D": "Face-to-face interactions are essential for fostering creativity and maintaining a strong organizational identity.", "E": "Eliminating commuting time and granting schedule autonomy leads to higher employee satisfaction and output.", "F": "Companies should completely abandon physical offices to maximize financial savings and global hiring.", "G": "Hybrid work models are primarily designed to reduce the operational costs of maintaining large office spaces."}'::jsonb, '{"gtype": "matching"}'::jsonb, '2026-12-04T07:05:37.072676+00:00', '2026-12-04T07:05:37.072676+00:00'),
  (3388, 3, 2026, NULL, 'In an era where digital devices are deeply integrated into our daily routines, the concept of "digital minimalism" has emerged as a vital philosophy for maintaining mental well-being. Advocates of this lifestyle argue that constantly bombarded by notifications, individuals often find themselves trapped in a cycle of compulsive checking, which not only fragments their attention but also elevates stress levels. Rather than rejecting technology entirely, digital minimalists intentionally curate their online interactions, ensuring that every tool they use serves a clear and meaningful purpose. Consequently, by reclaiming their cognitive resources, they are able to foster deeper real-world connections and engage more fully in activities that genuinely enrich their lives. Ultimately, this mindful approach reminds us that true freedom lies not in having access to endless information, but in possessing the discipline to disconnect when necessary.', 'text', NULL, NULL, '{"gtype": "translation_full"}'::jsonb, '2026-12-04T07:05:37.072676+00:00', '2026-12-04T07:05:37.072676+00:00')
ON CONFLICT DO NOTHING;

SELECT setval(pg_get_serial_sequence('question_groups', 'id'), (SELECT MAX(id) FROM question_groups));
