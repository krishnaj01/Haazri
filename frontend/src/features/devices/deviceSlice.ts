import { createSlice, type PayloadAction } from '@reduxjs/toolkit';

/** UI state for reviewers working through device-change requests. */
interface DeviceUiState {
  reviewingStudentId: string | null;
}

const initialState: DeviceUiState = { reviewingStudentId: null };

const deviceSlice = createSlice({
  name: 'devices',
  initialState,
  reducers: {
    historyOpened(state, { payload }: PayloadAction<string>) {
      state.reviewingStudentId = payload;
    },
    historyClosed(state) {
      state.reviewingStudentId = null;
    },
  },
  selectors: { selectReviewingStudent: (state) => state.reviewingStudentId },
});

export const { historyOpened, historyClosed } = deviceSlice.actions;
export const { selectReviewingStudent } = deviceSlice.selectors;
export default deviceSlice;
