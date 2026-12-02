interface Window {
  UniSpaceI18n: {
    languages: string[];
    register(lang: string, entries: Record<string, string>): void;
    current(): string;
    setLanguage(lang: string): void;
    t(key: string, vars?: Record<string, string | number>): string;
    reasons(list: any[] | undefined, fallback: any): any;
    apply(root?: ParentNode): void;
  };
  UniSpaceApi: {
    faculties(): Promise<any[]>;
    groups(facultyId: string): Promise<any[]>;
    professors(facultyId: string): Promise<any[]>;
    classrooms(facultyId?: string): Promise<any[]>;
    freeClassrooms(params: Record<string, any>): Promise<any[]>;
    schedule(params: Record<string, any>): Promise<any>;
    announcements(params?: Record<string, any>): Promise<any[]>;
    postAnnouncement(body: Record<string, any>): Promise<any>;
    deleteAnnouncement(id: string): Promise<any>;
    calendarSemester(): Promise<any>;
    calendarToken(): Promise<any>;
    regenerateCalendarToken(): Promise<any>;
    saveStudyProfile(facultyId: string, formationId: string): Promise<any>;
    academicPeriods(): Promise<any[]>;
    adminAcademicPeriods(): Promise<any[]>;
    createAcademicPeriod(body: Record<string, any>): Promise<any>;
    updateAcademicPeriod(id: string, body: Record<string, any>): Promise<any>;
    deleteAcademicPeriod(id: string): Promise<null>;
    createBooking(body: Record<string, any>): Promise<any>;
    myBookings(): Promise<any[]>;
    cancelBooking(id: string): Promise<any>;
    pendingBookings(): Promise<any[]>;
    decideBooking(id: string, body: Record<string, any>): Promise<any>;
    adminBookings(params?: Record<string, any>): Promise<{
      items: any[];
      total: number;
      limit: number;
      offset: number;
    }>;
    adminCancelBooking(id: string, body?: Record<string, any>): Promise<any>;
    adminClassrooms(facultyId?: string): Promise<any[]>;
    patchAdminClassroom(id: string, body: Record<string, any>): Promise<any>;
    adminUsers(params?: Record<string, any>): Promise<{
      items: any[];
      total: number;
      limit: number;
      offset: number;
    }>;
    changeUserRole(id: string, role: string): Promise<any>;
    adminInvitations(): Promise<any[]>;
    dataImport(): Promise<any>;
    startDataImport(confirm?: string[]): Promise<any>;
    dataConflicts(): Promise<any>;
    acceptConflicts(fingerprints: string[]): Promise<any>;
    createInvitation(body: Record<string, any>): Promise<any>;
    revokeInvitation(id: string): Promise<null>;
    professorTimetable(weekStart: string): Promise<any>;
    movableActivities(): Promise<any>;
    professorAvailability(
      day: string,
      groupIds?: string[],
      excludeActivityId?: string | null,
    ): Promise<any>;
    moveActivity(
      id: string,
      body: Record<string, any>,
      preview?: boolean,
    ): Promise<any>;
    professorSubjects(): Promise<any>;
    professorInterval(
      day: string,
      start: string,
      end: string,
      groupIds: string[],
    ): Promise<any>;
    scheduleExam(body: Record<string, any>, preview?: boolean): Promise<any>;
    cancelExam(id: string): Promise<any>;
  };
  UniSpaceAuth: {
    ready: Promise<any>;
    user(): any;
    roleLabel(role: string): string;
    isAdmin(): boolean;
    logout(): Promise<void>;
  };
  UniSpaceBookings: {
    link(params: Record<string, any>): string;
    readPrefill(search: string): Record<string, any>;
    statusInfo(status: string): { key: string; pill: string };
    canCancel(booking: any): boolean;
  };
  UniSpaceGrid: {
    render(
      container: HTMLElement,
      items: any[],
      onSelect?: (item: any) => void,
      freeSlots?: any[],
      options?: { hourly?: boolean; holidays?: boolean[] },
    ): HTMLElement;
    toMinutes(hhmm: string): number;
  };
  UniSpaceModules: {
    list: Array<{
      number: number;
      startMin: number;
      endMin: number;
      start: string;
      end: string;
    }>;
    hours: Array<{
      number: number;
      startMin: number;
      endMin: number;
      start: string;
      end: string;
    }>;
    hourRows: Array<{
      number: number;
      startMin: number;
      endMin: number;
      start: string;
      end: string;
    }>;
    hoursEndMin: number;
    typeOnDate(periods: any[], iso: string, facultyId?: string): string;
    weekInfo(
      periods: any[],
      mondayIso: string,
      facultyId?: string,
    ): { type: string; hourly: boolean; days: string[] };
    nextExamSession(
      periods: any[],
      todayIso: string,
      facultyIds?: string[],
    ): any | null;
    slotsFor(type: string): any[];
    clock(min: number): string;
    endMin: number;
    end: string;
  };
  UniSpaceUI: Record<string, any>;
  UniSpaceMove: {
    open(onMoved?: () => void): void;
  };
  UniSpaceExam: {
    open(onDone?: () => void): void;
  };
  UniSpaceBumpPreview: {
    create(container: HTMLElement): {
      show(plan: any, options: Record<string, any>): void;
      loading(): void;
      failed(): void;
      clear(): void;
      redraw(): void;
      isOpen(): boolean;
    };
  };
}
