import { defaultStvSeats } from './dcHouse';

/** National STV seats at the House tab's opening settings (rank-7 ballots, double map, 5% turnout
 *  gap, DC not a state), so a chart off the House tab sizes parties by the chamber the House tab
 *  first shows. */
export const DEFAULT_HOUSE_SEATS = defaultStvSeats(false);
