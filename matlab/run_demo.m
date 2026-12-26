function result = run_demo(imagePath, outputDir)
%RUN_DEMO Process an image and export six-stage visualization plus JSON.
root=fileparts(fileparts(mfilename('fullpath')));
if nargin<1, imagePath=fullfile(root,'shared','fixtures','night.png'); end
if nargin<2, outputDir=fullfile(root,'output','matlab'); end
if ~exist(outputDir,'dir'), mkdir(outputDir); end
[result,stages]=anpr(imagePath);
fig=show_pipeline(result,stages,'off');
cleanup=onCleanup(@() close(fig)); %#ok<NASGU>
exportgraphics(fig,fullfile(outputDir,'pipeline.png'),'Resolution',150);
fid=fopen(fullfile(outputDir,'result.json'),'w'); assert(fid>=0,'Cannot open result.json');
fprintf(fid,'%s\n',jsonencode(result)); fclose(fid);
disp(result)
end
