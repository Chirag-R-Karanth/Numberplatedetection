function results=test_anpr()
%TEST_ANPR Regression tests; exports measured results to output/matlab_benchmark.csv.
root=fileparts(fileparts(mfilename('fullpath')));
opts=detectImportOptions(fullfile(root,'shared','fixtures','manifest.csv'),'TextType','string');
opts=setvartype(opts,{'file','expected'},'string');
manifest=readtable(fullfile(root,'shared','fixtures','manifest.csv'),opts);
n=height(manifest); predicted=strings(n,1); status=strings(n,1);
iou=nan(n,1); exact=false(n,1); similarity=nan(n,1); elapsed_ms=nan(n,1);
expected=manifest.expected; expected(ismissing(expected))="";
for k=1:n
    result=anpr(fullfile(root,'shared','fixtures',manifest.file(k)));
    predicted(k)=string(result.text); status(k)=string(result.status);
    elapsed_ms(k)=result.elapsed_ms;
    if ~isempty(result.mean_similarity), similarity(k)=result.mean_similarity; end
    if strlength(expected(k))>0
        if ~isempty(result.bbox_xyxy)
            b=table2array(manifest(k,{'x0','y0','x1','y1'})); a=result.bbox_xyxy;
            intersection=max(0,min(a(3),b(3))-max(a(1),b(1)))*max(0,min(a(4),b(4))-max(a(2),b(2)));
            area=@(x) (x(3)-x(1))*(x(4)-x(2));
            iou(k)=intersection/(area(a)+area(b)-intersection);
        end
        exact(k)=predicted(k)==expected(k) && status(k)=="recognized" && iou(k)>=.8;
    else
        exact(k)=predicted(k)=="" && status(k)=="not_found";
    end
end
file=manifest.file;
results=table(file,expected,predicted,status,iou,exact,similarity,elapsed_ms);
out=fullfile(root,'output'); if ~exist(out,'dir'), mkdir(out); end
writetable(results,fullfile(out,'matlab_benchmark.csv')); disp(results);
assert(all(exact),'Fixture regression failed');
blank=anpr(zeros(200,300,'uint8')); assert(strcmp(blank.status,'not_found'));
end
