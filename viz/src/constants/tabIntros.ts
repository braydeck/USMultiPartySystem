import type { TabIntroProps } from '../components/shared/TabIntro';

/**
 * Copy for the opening block of the Presidency (runoff view), Senate and House pages.
 * The House district and seat counts are read off public/data/housePartyList.json at the 5% turnout stop,
 * rank-7 ballots (153 districts and 871 seats on the double map without DC, 154 and 873 with DC); they
 * are pinned by tabIntros.test.ts so a rebuilt map cannot leave this copy stale.
 */

const SHARED_WHY = "The qualifying round keeps the winnowing that today's primaries do, and picks finalists in proportion to";

export const PRESIDENCY_INTRO: TabIntroProps = {
  lede: 'Two official rounds elect the president: a qualifying round that narrows the field, and a ranked runoff that picks the winner.',
  requirement: "Electors chosen in a manner set by each state's legislature cast the votes that elect a single president. Congress has power to protect the right to vote in presidential elections.",
  citation: 'Art. II, §1; the enforcement clauses of the 15th, 19th, 24th, and 26th Amendments; Burroughs v. United States (1934).',
  does: [
    { lead: 'Qualifying round:', text: 'four groups of states vote one after another in a single STV count that cuts 27 candidates to five.' },
    { lead: 'Runoff:', text: 'voters rank the five finalists, and IRV or Condorcet picks one national winner.' },
    { lead: 'Electors:', text: 'each state splits its electors between the top two finalists according to how voters ranked them.' },
  ],
  why: `${SHARED_WHY} the electorate. A ranked runoff favors the candidate most voters can accept.`,
};

export const SENATE_INTRO: TabIntroProps = {
  lede: "Each state elects one senator at a time, so seats can't be allocated proportionally. Senate races use the same two rounds as the presidency.",
  requirement: 'Two senators for each state, elected by popular vote to staggered six-year terms. Every state has equal representation.',
  citation: 'Art. I, §3; 17th Amendment; Art. V (no state loses its equal share without its consent).',
  does: [
    { lead: 'Qualifying round:', text: 'an STV count cuts about 11 candidates to five.' },
    { lead: 'Runoff:', text: 'voters rank the five, and Condorcet or IRV picks the winner.' },
    { lead: 'Plurality + fusion:', text: "today's one-mark ballot, with parties free to back a shared nominee." },
  ],
  why: `${SHARED_WHY} the state's voters. A ranked runoff favors the candidate most voters can accept.`,
};

/** District and seat counts by map and DC setting, from housePartyList.json (STV and Party List districts). */
export const HOUSE_DISTRICTS = {
  double: { noDC: { districts: 153, seats: 871, min: 2, max: 9 }, dc: { districts: 154, seats: 873, min: 2, max: 9 } },
  triple: { noDC: { districts: 277, seats: 1722, min: 3, max: 10 }, dc: { districts: 278, seats: 1726, min: 3, max: 10 } },
} as const;

export function houseIntro(wyoming: 'double' | 'triple', dcOn: boolean): TabIntroProps {
  const d = HOUSE_DISTRICTS[wyoming][dcOn ? 'dc' : 'noDC'];
  return {
    lede: 'If the nine groups of voters in this survey became parties and the House were elected proportionally, the chamber could look like this. Three varieties of proportional representation are shown here.',
    requirement: 'Seats are allocated to states by population. Congress, which has power to set how its members are elected, has required single-member districts since 1967.',
    citation: 'Art. I, §2 and the 14th Amendment, §2 (apportionment); Art. I, §4, cl. 1, the Elections Clause ("Congress may at any time by Law make or alter such Regulations"); 2 U.S.C. §2c.',
    does: [
      { lead: 'Districts:', text: `${d.seats.toLocaleString('en-US')} seats in ${d.districts} districts, each electing ${d.min} to ${d.max} members.` },
      { lead: 'Counting:', text: 'STV, Party List, or MMP turns votes into seats.' },
      { lead: 'Reserve:', text: 'an optional statewide reserve of about 20% of seats goes to parties that came up short.' },
    ],
    why: 'Proportional representation makes more votes count, lets more than two parties win seats, and gives the House a membership that matches how the country votes.',
    whyMore: {
      heading: 'Why twice the size',
      text: 'The House has had 435 seats since 1913, when the country had about 97 million people. Each member now represents about 760,000 residents, more than in any other OECD democracy. Doubling the House halves each member\'s constituency and puts more members on the committees that write laws and oversee the executive branch.',
    },
  };
}
