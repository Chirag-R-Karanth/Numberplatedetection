function [result, stages] = anpr(inputImage, templateFile)
%ANPR Classical single-row license plate recognition.
%   [result, stages] = ANPR(imageOrPath, templateFile)
%   Bounding box: zero-based [x0 y0 x1 y1], right/bottom exclusive.
%   Requires Image Processing Toolbox. No OCR model or Python dependency.
if nargin < 2
    root = fileparts(fileparts(mfilename('fullpath')));
    templateFile = fullfile(root,'shared','templates.csv');
end
if ischar(inputImage) || isstring(inputImage)
    [inputImage,map] = imread(inputImage);
    if ~isempty(map), inputImage = ind2rgb(inputImage,map); end
end
if ndims(inputImage)==3
    gray = im2double(rgb2gray(inputImage(:,:,1:3)));
else
    gray = im2double(inputImage);
end
timer = tic;
g = stretch(gray);
[labels, bank] = loadBank(templateFile);
candidate = locate(g,labels,bank);
result = struct('status','not_found','text','','bbox_xyxy',[], ...
    'mean_similarity',[],'character_scores',[],'format_valid',false,'elapsed_ms',0);
stages = struct('original',inputImage,'gray',gray,'enhanced',g, ...
    'plate',[],'mask',[],'glyphs',{{}});
if ~isempty(candidate)
    valid = formatValid(candidate.text);
    conf = mean(candidate.scores)>=.78 && min(candidate.scores)>=.63;
    result.status = 'uncertain';
    if valid && conf, result.status = 'recognized'; end
    result.text = candidate.text;
    result.bbox_xyxy = candidate.box;
    result.character_scores = candidate.scores;
    result.mean_similarity = mean(candidate.scores);
    result.format_valid = valid;
    stages.plate = candidate.plate;
    stages.mask = candidate.mask;
    stages.glyphs = candidate.glyphs;
end
result.elapsed_ms = toc(timer)*1000;
end

function x = percentile(a,p)
v=sort(a(:)); j=1+(numel(v)-1)*p; lo=floor(j); hi=ceil(j);
x=v(lo)+(j-lo)*(v(hi)-v(lo));
end

function g = stretch(g)
lo=percentile(g,.01); hi=percentile(g,.99);
if hi-lo<8/255, g=zeros(size(g)); return; end
g=min(max((g-lo)/(hi-lo),0),1);
end

function v = otsu(g)
bins = min(255,floor(g(:)*256))+1;
histogram=accumarray(bins,1,[256,1]);
p=histogram/sum(histogram); w=cumsum(p); m=cumsum(p.*(0:255)');
[~,j]=max((m(end)*w-m).^2./max(w.*(1-w),1e-12)); v=(j-1)/255;
end

function [labels, bank] = loadBank(path)
fid=fopen(path,'r'); assert(fid>=0,'Cannot open template bank: %s',path);
cleanup=onCleanup(@() fclose(fid)); %#ok<NASGU>
C=textscan(fid,'%s%s%s','Delimiter',',','HeaderLines',1);
labels=cellfun(@(x) x(1),C{1});
bank=false(numel(labels),384);
for j=1:numel(labels)
    assert(numel(C{3}{j})==384,'Invalid glyph template');
    bank(j,:)=C{3}{j}=='1';
end
end

function glyph = normalize(mask)
[y,x]=find(mask); crop=mask(min(y):max(y),min(x):max(x));
r=min(size(crop,1)-1,floor(((0:23)+.5)*size(crop,1)/24))+1;
c=min(size(crop,2)-1,floor(((0:15)+.5)*size(crop,2)/16))+1;
glyph=crop(r,c);
end

function [mask,glyphs] = segment(plate)
[h,w]=size(plate); dy=max(1,round(.12*h)); dx=max(1,round(.035*w));
inner=plate(dy+1:h-dy,dx+1:w-dx);
glyphs={}; mask=false(size(inner));
if min(size(inner))<4 || max(inner(:))-min(inner(:))<.13, return; end
mask=inner<min(.70,max(.23,otsu(inner)+.06));
mask=bwareaopen(mask,max(3,floor(size(inner,1)*.12)),8);
active=any(mask,1); transitions=diff([0,double(active),0]);
starts=find(transitions==1); ends=find(transitions==-1)-1;
for j=1:numel(starts)
    a=starts(j); b=ends(j); piece=mask(:,a:b);
    [y,~]=find(piece);
    if ~isempty(y) && b-a+1>=2 && max(y)-min(y)+1>=.35*size(inner,1) && b-a+1<=.9*h
        glyphs{end+1}=normalize(piece); %#ok<AGROW>
    end
end
end

function [text,scores] = classify(glyphs,labels,bank)
text=repmat(' ',1,numel(glyphs)); scores=zeros(1,numel(glyphs));
for j=1:numel(glyphs)
    v=reshape(glyphs{j}.',1,[]);
    agreement=mean(bank==v,2);
    [scores(j),k]=max(agreement); text(j)=labels(k);
end
end

function valid = formatValid(text)
valid=~isempty(regexp(text,'^[A-Z]{2}[0-9]{2}[A-Z]{1,3}[0-9]{4}$','once'));
end

function best = locate(g,labels,bank)
[h,w]=size(g); best=[]; bestScore=-Inf; seen=zeros(0,4);
for threshold=[max(.35,otsu(g)),.58,.72]
    cc=bwconncomp(imclose(g>threshold,strel('rectangle',[3 5])),8);
    for j=1:cc.NumObjects
        [ys,xs]=ind2sub([h w],cc.PixelIdxList{j});
        x0=min(xs); y0=min(ys); x1=max(xs); y1=max(ys);
        bh=y1-y0+1; bw=x1-x0+1; ratio=bw/bh; fraction=bh*bw/(h*w);
        if ratio<2.5 || ratio>7.5 || bh<14 || bw<55 || fraction<.008 || fraction>.45, continue; end
        box=[x0-1 y0-1 x1 y1];
        if ismember(box,seen,'rows'), continue; end
        seen(end+1,:)=box; %#ok<AGROW>
        plate=g(y0:y1,x0:x1); fill=mean(plate(:)>threshold);
        if fill<.45 || percentile(plate,.9)-percentile(plate,.1)<.20, continue; end
        [mask,glyphs]=segment(plate);
        if numel(glyphs)<7 || numel(glyphs)>12, continue; end
        [text,scores]=classify(glyphs,labels,bank);
        score=mean(scores)+.1*formatValid(text)+.04*fill;
        if score>bestScore
            bestScore=score;
            best=struct('box',box,'plate',plate,'mask',mask,'glyphs',{glyphs}, ...
                'text',text,'scores',scores);
        end
    end
end
end
