[Setup]
AppId=PrayerDesk.Local
AppName=صلاتي
AppVersion=1.5.1
VersionInfoVersion=1.5.1.0
SetupIconFile=Salati.ico
DefaultDirName={localappdata}\Programs\Salati
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=dist
OutputBaseFilename=Salati-Setup
Compression=lzma2/fast
UninstallDisplayIcon={app}\Salati.exe
WizardStyle=modern
DisableProgramGroupPage=yes

[Languages]
Name: "arabic"; MessagesFile: "compiler:Languages\Arabic.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "build\notices\*"; DestDir: "{app}\notices"; Flags: ignoreversion
Source: "Readme-AR.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\Salati.exe"; DestDir: "{app}"; Flags: ignoreversion

[InstallDelete]
Type: files; Name: "{userprograms}\PrayerDesk.lnk"
Type: files; Name: "{userdesktop}\PrayerDesk.lnk"

[Icons]
Name: "{userprograms}\صلاتي"; Filename: "{app}\Salati.exe"; AppUserModelID: "Salati.Desktop"
Name: "{userdesktop}\صلاتي"; Filename: "{app}\Salati.exe"; AppUserModelID: "Salati.Desktop"

[Messages]
arabic.FinishedHeadingLabel=اكتمل تثبيت صلاتي
arabic.FinishedLabel=يمكنك فتح صلاتي من أيقونته بجانب الساعة أثناء عمله في الخلفية.
english.FinishedHeadingLabel=Salati is installed
english.FinishedLabel=When Salati is running in the background, click its icon near the clock to open it.

[CustomMessages]
arabic.OpenNow=فتح صلاتي الآن
english.OpenNow=Open Salati now
arabic.AutoStart=تشغيل صلاتي في الخلفية مع ويندوز
english.AutoStart=Start Salati in the background when I sign in
arabic.StartError=تعذّر تغيير إعداد بدء التشغيل. أعد المحاولة أو غيّر الخيار لاحقًا في إعدادات صلاتي.
english.StartError=Could not change startup. Try again or change this later in Salati settings.

[Run]
Filename: "{app}\Salati.exe"; Description: "{cm:OpenNow}"; Flags: nowait postinstall skipifsilent

Filename: "{app}\Salati.exe"; Flags: nowait; Check: RestartAfterUpdate

[Code]
const
  StartupKey = 'Software\Microsoft\Windows\CurrentVersion\Run';

var
  AutoStartBox: TNewCheckBox;
  DefaultAutoStart: Boolean;

function RestartAfterUpdate: Boolean;
begin
  Result := WizardSilent and (ExpandConstant('{param:SALATIUPDATE|0}') = '1');
end;

function StartupCommand: String;
begin
  Result := ExpandConstant('"{app}\Salati.exe" --background');
end;

procedure InitializeWizard;
begin
  DefaultAutoStart := RegValueExists(HKCU, StartupKey, 'Salati') or
    (GetPreviousData('StartupOffered', '') = '');
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  if not WizardSilent then
    SetPreviousData(PreviousDataKey, 'StartupOffered', '1');
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if (CurPageID <> wpFinished) or WizardSilent or
     (not WizardForm.RunList.Visible) or (AutoStartBox <> nil) then Exit;
  with TNewProgressBar.Create(WizardForm) do begin
    Parent := WizardForm.FinishedPage;
    SetBounds(WizardForm.RunList.Left, WizardForm.RunList.Top, WizardForm.RunList.Width, ScaleY(9));
    Max := 100;
    Position := 100;
  end;
  AutoStartBox := TNewCheckBox.Create(WizardForm);
  with AutoStartBox do begin
    Parent := WizardForm.FinishedPage;
    Caption := CustomMessage('AutoStart');
    Left := WizardForm.RunList.Left;
    Top := WizardForm.RunList.Top + ScaleY(23);
    Width := WizardForm.RunList.Width;
    Height := ScaleY(24);
    Checked := DefaultAutoStart;
    TabOrder := WizardForm.RunList.TabOrder;
  end;
  WizardForm.RunList.Height := WizardForm.RunList.Height - ScaleY(51);
  WizardForm.RunList.Top := AutoStartBox.Top + ScaleY(28);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID <> wpFinished) or (AutoStartBox = nil) then Exit;
  if AutoStartBox.Checked then
    Result := (Length(StartupCommand) <= 260) and
      RegWriteStringValue(HKCU, StartupKey, 'Salati', StartupCommand)
  else if RegValueExists(HKCU, StartupKey, 'Salati') then
    Result := RegDeleteValue(HKCU, StartupKey, 'Salati');
  if not Result then
    Result := MsgBox(CustomMessage('StartError'), mbError, MB_RETRYCANCEL) = IDCANCEL;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Current: String;
begin
  if (CurUninstallStep = usUninstall) and
     RegQueryStringValue(HKCU, StartupKey, 'Salati', Current) and
     (CompareText(Current, StartupCommand) = 0) then
    RegDeleteValue(HKCU, StartupKey, 'Salati');
end;
