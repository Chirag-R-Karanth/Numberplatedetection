function fig = show_pipeline(result, stages, visible)
%SHOW_PIPELINE Inspect the original, crop and individual normalized glyphs.
if nargin<3, visible='on'; end
fig=figure('Name','Classical ANPR','Color','white','Visible',visible, ...
    'Position',[100 100 1240 650]);
t=tiledlayout(fig,2,3,'Padding','compact','TileSpacing','compact');
nexttile; imshow(stages.original); title('1. Input / localization');
if ~isempty(result.bbox_xyxy)
    b=result.bbox_xyxy; hold on;
    rectangle('Position',[b(1)+.5 b(2)+.5 b(3)-b(1) b(4)-b(2)], ...
        'EdgeColor',[0 .8 .45],'LineWidth',2); hold off;
end
nexttile; imshow(stages.gray); title('2. Grayscale');
nexttile; imshow(stages.enhanced); title('3. Contrast stretch');
nexttile; if ~isempty(stages.plate), imshow(stages.plate); else, axis off; end
title('4. Cropped plate');
nexttile; if ~isempty(stages.mask), imshow(~stages.mask); else, axis off; end
title('5. Binary character mask');
nexttile;
if ~isempty(stages.glyphs)
    strip=false(24,0);
    for k=1:numel(stages.glyphs), strip=[strip stages.glyphs{k} false(24,3)]; end %#ok<AGROW>
    imshow(~strip); title(['6. Glyphs: ' result.text],'Interpreter','none');
else
    axis off; title('6. Normalized glyphs');
end
title(t,sprintf('%s | %s',result.status,result.text),'Interpreter','none');
end
