% MATLAB preprocessing stage invoked by Python with -batch preprocess_job.
% Use paths passed via environment variables (not interpolated MATLAB code).
% Input is an EXIF-normalized 8-bit grayscale PNG; output is 16-bit PNG.
inputPath = getenv('ANPR_INPUT');
outputPath = getenv('ANPR_ENHANCED');
assert(~isempty(inputPath) && ~isempty(outputPath), 'Missing job paths');
gray = imread(inputPath);
assert(ismatrix(gray) && isa(gray,'uint8'), 'Expected grayscale uint8 PNG');
g = double(gray)/255;
v = sort(g(:));
j = 1+(numel(v)-1)*[.01,.99];
lo = v(floor(j(1))) + (j(1)-floor(j(1)))*(v(ceil(j(1)))-v(floor(j(1))));
hi = v(floor(j(2))) + (j(2)-floor(j(2)))*(v(ceil(j(2)))-v(floor(j(2))));
if hi-lo < 8/255
    g = zeros(size(g));
else
    g = min(max((g-lo)/(hi-lo),0),1);
end
imwrite(uint16(round(65535*g)),outputPath);
